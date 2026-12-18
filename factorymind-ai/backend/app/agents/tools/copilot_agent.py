from typing import Any

from fastapi import status
from langchain_core.tools import StructuredTool
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AppError
from app.core.logging import logger
from app.ml.inference.anomaly_detector import anomaly_detector
from app.ml.inference.predictor import failure_predictor
from app.models.chat import Conversation, ConversationMessage
from app.models.investigation import InvestigationReport
from app.models.machine import SensorReading
from app.models.maintenance import MaintenanceRecord
from app.models.user import User
from app.rag.generation.rag_service import rag_service
from app.services.knowledge_service import get_allowed_factory_ids_for_user
from app.services.machine_service import get_machine_or_404


def _build_copilot_tools(db: Session, user: User, default_machine_id: int | None) -> tuple[list[StructuredTool], list[dict], list[str]]:
    collected_citations: list[dict] = []
    tools_used: list[str] = []

    def get_machine_telemetry(machine_id: int | None = None) -> str:
        """Fetch latest sensor readings, status, health score, and risk level for a machine."""
        tools_used.append("get_machine_telemetry")
        mid = machine_id or default_machine_id
        if not mid:
            return "No machine_id specified."
        try:
            machine = get_machine_or_404(db, mid, user)
        except AppError as exc:
            return exc.message

        reading = db.execute(
            select(SensorReading)
            .where(SensorReading.machine_id == machine.id)
            .order_by(SensorReading.id.desc())
            .limit(1)
        ).scalar_one_or_none()
        if not reading:
            return (
                f"Machine {machine.machine_code} ({machine.name}): status={machine.status}, "
                f"health_score={machine.health_score}, risk_level={machine.risk_level}. "
                "No sensor readings are available in PostgreSQL."
            )
        sim_label = "SIMULATED" if reading.is_simulated else "CSV/HISTORICAL"
        return (
            f"Machine {machine.machine_code} ({machine.name}, type={machine.machine_type}): "
            f"status={machine.status}, health_score={machine.health_score}, risk_level={machine.risk_level}. "
            f"Latest reading [{sim_label}]: AirTemp={reading.air_temperature_k} K, "
            f"ProcessTemp={reading.process_temperature_k} K, Speed={reading.rotational_speed_rpm} rpm, "
            f"Torque={reading.torque_nm} Nm, ToolWear={reading.tool_wear_min} min, "
            f"ConfirmedFailureFlag={reading.machine_failure}."
        )

    def run_ml_diagnostics(machine_id: int | None = None) -> str:
        """Run ML failure prediction (XGBoost/SHAP) and Isolation Forest anomaly detection on latest readings."""
        tools_used.append("run_ml_diagnostics")
        mid = machine_id or default_machine_id
        if not mid:
            return "No machine_id specified."
        try:
            machine = get_machine_or_404(db, mid, user)
        except AppError as exc:
            return exc.message

        reading = db.execute(
            select(SensorReading)
            .where(SensorReading.machine_id == machine.id)
            .order_by(SensorReading.id.desc())
            .limit(1)
        ).scalar_one_or_none()
        if not reading:
            return f"No telemetry available for machine {machine.machine_code} to run ML inference."

        vec = {
            "product_type": reading.product_type or "M",
            "air_temperature_k": reading.air_temperature_k,
            "process_temperature_k": reading.process_temperature_k,
            "rotational_speed_rpm": reading.rotational_speed_rpm,
            "torque_nm": reading.torque_nm,
            "tool_wear_min": reading.tool_wear_min,
        }
        parts = []
        if failure_predictor.is_ready():
            p = failure_predictor.predict(vec)
            top = ", ".join(f"{f['feature']}={f['value']} (SHAP {f['shap_value']:+.3f})" for f in p["top_features"][:4])
            parts.append(f"Predicted failure probability={p['failure_probability']*100:.1f}%. Top SHAP drivers: {top}.")
        else:
            parts.append("Failure prediction model not trained.")
        if anomaly_detector.is_ready():
            a = anomaly_detector.detect(vec)
            parts.append(f"Anomaly score={a['anomaly_score']:.2f} (is_anomaly={a['is_anomaly']}, severity={a['severity']}). {a['explanation']}")
        return " ".join(parts)

    def get_maintenance_and_investigations(machine_id: int | None = None) -> str:
        """Retrieve previous maintenance records and AI investigation reports for a machine."""
        tools_used.append("get_maintenance_and_investigations")
        mid = machine_id or default_machine_id
        if not mid:
            return "No machine_id specified."
        try:
            machine = get_machine_or_404(db, mid, user)
        except AppError as exc:
            return exc.message

        records = (
            db.execute(
                select(MaintenanceRecord)
                .where(MaintenanceRecord.machine_id == machine.id)
                .order_by(MaintenanceRecord.performed_at.desc())
                .limit(5)
            )
            .scalars()
            .all()
        )
        reports = (
            db.execute(
                select(InvestigationReport)
                .where(InvestigationReport.machine_id == machine.id)
                .order_by(InvestigationReport.created_at.desc())
                .limit(3)
            )
            .scalars()
            .all()
        )
        rec_text = (
            "; ".join(f"[{r.maintenance_type}] {r.title} ({r.outcome})" for r in records)
            if records
            else "No maintenance records logged."
        )
        rep_text = (
            "; ".join(
                f"Report #{inv.id} [{inv.status}, {inv.risk_level}]: {inv.summary or inv.trigger_reason}"
                for inv in reports
            )
            if reports
            else "No investigation reports exist."
        )
        return f"Maintenance History: {rec_text}\nRecent Investigations: {rep_text}"

    def search_technical_manuals(query: str) -> str:
        """Search industrial manuals, SOPs, and troubleshooting guides using Hybrid RAG."""
        tools_used.append("search_technical_manuals")
        allowed_factories = get_allowed_factory_ids_for_user(db, user)
        rag_out = rag_service.query(
            query=query,
            top_k=4,
            allowed_factory_ids=allowed_factories,
            generate_answer=False,
        )
        results = rag_out.get("results", [])
        if not results:
            return "No matching documentation found in the Knowledge Base."
        from app.rag.generation.rag_service import build_citations

        collected_citations.extend(build_citations(results))
        return "\n".join(
            f"[{r['document_name']} p.{r.get('page_number')}]: {r['content'][:400]}"
            for r in results
        )

    tools = [
        StructuredTool.from_function(
            func=get_machine_telemetry,
            name="get_machine_telemetry",
            description="Get latest sensor readings, status, health score, and risk level for a machine ID.",
        ),
        StructuredTool.from_function(
            func=run_ml_diagnostics,
            name="run_ml_diagnostics",
            description="Run ML failure prediction, SHAP feature attribution, and Isolation Forest anomaly detection.",
        ),
        StructuredTool.from_function(
            func=get_maintenance_and_investigations,
            name="get_maintenance_and_investigations",
            description="Get maintenance history records and latest LangGraph investigation reports for a machine ID.",
        ),
        StructuredTool.from_function(
            func=search_technical_manuals,
            name="search_technical_manuals",
            description="Search indexed maintenance manuals, SOPs, and troubleshooting guides via Hybrid RAG.",
        ),
    ]
    return tools, collected_citations, tools_used


def chat_with_copilot(
    db: Session,
    user: User,
    message: str,
    conversation_id: int | None = None,
    factory_id: int | None = None,
    machine_id: int | None = None,
) -> dict[str, Any]:
    if machine_id is not None:
        machine = get_machine_or_404(db, machine_id, user)
        factory_id = machine.factory_id

    if conversation_id is not None:
        conv = db.execute(
            select(Conversation).where(
                Conversation.id == conversation_id,
                Conversation.user_id == user.id,
            )
        ).scalar_one_or_none()
        if not conv:
            raise AppError("Conversation not found.", status.HTTP_404_NOT_FOUND)
    else:
        conv = Conversation(
            user_id=user.id,
            factory_id=factory_id,
            machine_id=machine_id,
            title=message[:80],
        )
        db.add(conv)
        db.flush()

    user_msg = ConversationMessage(
        conversation_id=conv.id,
        role="user",
        content=message.strip(),
    )
    db.add(user_msg)
    db.flush()

    target_machine_id = machine_id or conv.machine_id
    tools, collected_citations, tools_used = _build_copilot_tools(db, user, target_machine_id)

    assistant_reply = ""
    tool_call_records: list[dict[str, Any]] = []

    if settings.GROQ_API_KEY:
        try:
            from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
            from langchain_groq import ChatGroq

            llm = ChatGroq(
                api_key=settings.GROQ_API_KEY,
                model=settings.GROQ_MODEL,
                temperature=0.1,
            ).bind_tools(tools)

            tool_map = {t.name: t for t in tools}
            messages: list[Any] = [
                SystemMessage(
                    content=(
                        "You are FactoryMind AI's Maintenance Copilot. You MUST use the available tools to "
                        "retrieve real machine telemetry, ML predictions/SHAP, maintenance history, and technical "
                        "manual excerpts before answering. Never fabricate sensor readings, maintenance records, or "
                        "manual citations. When data is unavailable, clearly state so. "
                        f"Active machine_id context: {target_machine_id}."
                    )
                ),
                HumanMessage(content=message),
            ]

            for _ in range(4):
                ai_resp = llm.invoke(messages)
                messages.append(ai_resp)
                if not getattr(ai_resp, "tool_calls", None):
                    assistant_reply = str(ai_resp.content)
                    break
                for tc in ai_resp.tool_calls:
                    name = tc["name"]
                    args = tc.get("args", {})
                    tool_call_records.append({"tool": name, "args": args})
                    fn = tool_map.get(name)
                    out = fn.invoke(args) if fn else f"Unknown tool {name}"
                    messages.append(ToolMessage(content=str(out), tool_call_id=tc["id"]))
            if not assistant_reply:
                assistant_reply = str(messages[-1].content)
        except Exception as exc:
            logger.warning("Groq Copilot tool-calling failed (%s); falling back to tool synthesis.", exc)

    if not assistant_reply:
        # Deterministic multi-tool orchestration when GROQ_API_KEY is absent
        tool_map = {t.name: t for t in tools}
        sections: list[str] = []
        if target_machine_id:
            sections.append("### Machine Telemetry & Status\n" + tool_map["get_machine_telemetry"].invoke({"machine_id": target_machine_id}))
            sections.append("### ML & Anomaly Diagnostics\n" + tool_map["run_ml_diagnostics"].invoke({"machine_id": target_machine_id}))
            sections.append("### Maintenance & Investigation History\n" + tool_map["get_maintenance_and_investigations"].invoke({"machine_id": target_machine_id}))
            tool_call_records.extend(
                [
                    {"tool": "get_machine_telemetry", "args": {"machine_id": target_machine_id}},
                    {"tool": "run_ml_diagnostics", "args": {"machine_id": target_machine_id}},
                    {"tool": "get_maintenance_and_investigations", "args": {"machine_id": target_machine_id}},
                ]
            )
        rag_text = tool_map["search_technical_manuals"].invoke({"query": message})
        tool_call_records.append({"tool": "search_technical_manuals", "args": {"query": message}})
        sections.append("### Technical Documentation Evidence\n" + rag_text)
        if not settings.GROQ_API_KEY:
            sections.append(
                "\n> *Note: Configure `GROQ_API_KEY` to enable full Groq Llama conversational synthesis over these tool outputs.*"
            )
        assistant_reply = "\n\n".join(sections)

    assistant_msg = ConversationMessage(
        conversation_id=conv.id,
        role="assistant",
        content=assistant_reply,
        tool_calls=tool_call_records or None,
        citations=collected_citations or None,
    )
    db.add(assistant_msg)
    db.commit()
    db.refresh(user_msg)
    db.refresh(assistant_msg)

    return {
        "conversation_id": conv.id,
        "user_message": user_msg,
        "assistant_message": assistant_msg,
        "tools_used": list(dict.fromkeys(tools_used)),
        "citations": collected_citations,
    }


def list_user_conversations(db: Session, user: User) -> list[Conversation]:
    return (
        db.execute(
            select(Conversation)
            .where(Conversation.user_id == user.id)
            .order_by(Conversation.updated_at.desc(), Conversation.created_at.desc())
        )
        .scalars()
        .all()
    )


def get_conversation_detail(db: Session, conversation_id: int, user: User) -> Conversation:
    conv = db.execute(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == user.id,
        )
    ).scalar_one_or_none()
    if not conv:
        raise AppError("Conversation not found.", status.HTTP_404_NOT_FOUND)
    return conv
