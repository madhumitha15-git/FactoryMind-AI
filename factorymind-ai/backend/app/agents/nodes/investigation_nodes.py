import json

from app.agents.state.investigation_state import InvestigationState
from app.core.config import settings
from app.core.logging import logger
from app.rag.generation.rag_service import build_citations, rag_service
from app.websocket.manager import ws_manager


def knowledge_retrieval_node(state: InvestigationState) -> dict:
    """Node 5/6: Query Hybrid RAG (Qdrant + BM25 + RRF + Reranker) for relevant manuals and SOPs."""
    history = list(state.get("node_history") or [])
    history.append("knowledge_retrieval")
    retry_count = int(state.get("retry_count") or 0)

    machine_ctx = state.get("machine_context") or {}
    anom = state.get("anomaly_output") or {}
    ml = state.get("ml_output") or {}

    query_parts = [state.get("trigger_reason", "")]
    if retry_count == 0:
        for flag in anom.get("domain_flags", []):
            query_parts.append(flag)
        for sensor in anom.get("unusual_sensors", [])[:2]:
            query_parts.append(f"{sensor['sensor']} {sensor['direction']}")
        for feat in ml.get("top_features", [])[:2]:
            query_parts.append(feat["feature"])
        if machine_ctx.get("machine_type"):
            query_parts.append(f"machine type {machine_ctx['machine_type']}")
    else:
        # Broadened fallback query on retry
        query_parts = ["spindle torque thermal dissipation tool wear maintenance SOP troubleshooting"]

    query = " ".join(p for p in query_parts if p).strip() or "machine maintenance inspection SOP"

    # First search factory-scoped or global docs
    rag_out = rag_service.query(
        query=query,
        top_k=5,
        factory_id=None,  # retrieve factory-matching + global docs via allowed_factory_ids
        allowed_factory_ids=[int(state["factory_id"])],
        generate_answer=False,
    )
    results = rag_out.get("results", [])
    citations = build_citations(results)

    ws_manager.broadcast_sync(
        "investigation_progress",
        {
            "investigation_id": state.get("investigation_id"),
            "machine_id": state.get("machine_id"),
            "node": "knowledge_retrieval",
            "status": "running",
        },
    )

    return {
        "rag_results": results,
        "citations": citations,
        "retry_count": retry_count + 1,
        "node_history": history,
    }


def root_cause_investigation_node(state: InvestigationState) -> dict:
    """Node 5/6: Synthesize observed facts, model predictions, possible causes, and confirmed causes."""
    history = list(state.get("node_history") or [])
    history.append("root_cause_investigation")

    facts = list(state.get("observed_facts") or [])
    ml = state.get("ml_output") or {}
    anom = state.get("anomaly_output") or {}
    latest = state.get("latest_reading") or {}
    rag_results = state.get("rag_results") or []
    maint_history = state.get("maintenance_history") or []

    possible_causes: list[str] = []
    confirmed_causes: list[str] = []

    # Check if latest reading has ground-truth failure flags
    if latest.get("machine_failure") is True:
        mode_map = {
            "twf": "Tool Wear Failure (TWF) confirmed in telemetry record",
            "hdf": "Heat Dissipation Failure (HDF) confirmed in telemetry record",
            "pwf": "Power Failure (PWF) confirmed in telemetry record",
            "osf": "Overstrain Failure (OSF) confirmed in telemetry record",
            "rnf": "Random Failure (RNF) recorded in telemetry",
        }
        for key, label in mode_map.items():
            if latest.get(key) is True:
                confirmed_causes.append(label)

    # Derive possible causes from domain signatures and SHAP drivers
    for flag in anom.get("domain_flags", []):
        if "HDF" in flag:
            possible_causes.append("Inadequate thermal dissipation / clogged heat exchanger or low coolant flow")
        if "PWF" in flag:
            possible_causes.append("Mechanical power excursion (VFD voltage instability, belt slip, or excessive cut load)")
        if "OSF" in flag:
            possible_causes.append("Spindle overstrain caused by excessive torque combined with worn cutting tool")
        if "TWF" in flag:
            possible_causes.append("Cutting insert flank wear exceeding safe lifecycle limit (>= 150-200 min)")

    if not possible_causes and ml.get("available"):
        top_feats = [f["feature"] for f in ml.get("top_features", [])[:3]]
        possible_causes.append(
            f"Model risk driven by {', '.join(top_feats)}; requires physical inspection to confirm root cause."
        )

    # Optional Groq Llama enrichment for structured root-cause narrative
    summary = ""
    if settings.GROQ_API_KEY and rag_results:
        try:
            from langchain_core.messages import HumanMessage, SystemMessage
            from langchain_groq import ChatGroq

            llm = ChatGroq(
                api_key=settings.GROQ_API_KEY,
                model=settings.GROQ_MODEL,
                temperature=0.1,
            )
            evidence_ctx = "\n".join(
                f"- [{c['document_name']} p.{c.get('page_number')}]: {c['content'][:300]}"
                for c in rag_results[:4]
            )
            prompt = json.dumps(
                {
                    "facts": facts,
                    "ml_prediction": state.get("model_predictions"),
                    "anomaly_flags": anom.get("domain_flags"),
                    "maintenance_history": maint_history[:3],
                    "candidate_causes": possible_causes,
                    "confirmed_causes": confirmed_causes,
                },
                default=str,
            )
            resp = llm.invoke(
                [
                    SystemMessage(
                        content=(
                            "You are a senior industrial reliability engineer. Summarize the root-cause investigation "
                            "in 3-5 concise sentences. Strictly separate OBSERVED FACTS, MODEL PREDICTIONS, and "
                            "POSSIBLE CAUSES vs CONFIRMED CAUSES. Cite retrieved manuals by document name. "
                            "Never invent sensor values."
                        )
                    ),
                    HumanMessage(content=f"Telemetry & ML Context:\n{prompt}\n\nManuals:\n{evidence_ctx}"),
                ]
            )
            summary = str(resp.content).strip()
        except Exception as exc:
            logger.warning("Groq LLM root cause synthesis fallback: %s", exc)

    if not summary:
        prob_pct = (
            f"{ml['failure_probability'] * 100:.1f}%"
            if ml.get("available")
            else "N/A"
        )
        summary = (
            f"Observed facts ({len(facts)} items) and ML failure prediction ({prob_pct} predicted probability; "
            f"distinct from confirmed failure) indicate {len(possible_causes)} possible cause(s). "
            + (f"Confirmed failure flags: {', '.join(confirmed_causes)}. " if confirmed_causes else "No confirmed failure in latest reading. ")
            + f"Retrieved {len(rag_results)} supporting technical document excerpt(s)."
        )

    ws_manager.broadcast_sync(
        "investigation_progress",
        {
            "investigation_id": state.get("investigation_id"),
            "machine_id": state.get("machine_id"),
            "node": "root_cause_investigation",
            "status": "running",
        },
    )

    return {
        "possible_causes": possible_causes,
        "confirmed_causes": confirmed_causes,
        "summary": summary,
        "node_history": history,
    }


def evidence_validation_node(state: InvestigationState) -> dict:
    """Node 7: Validate that recommendations are backed by telemetry and manual/SOP evidence."""
    history = list(state.get("node_history") or [])
    history.append("evidence_validation")

    rag_results = state.get("rag_results") or []
    latest = state.get("latest_reading")
    ml = state.get("ml_output") or {}

    supporting_evidence: list[dict] = []
    if latest:
        supporting_evidence.append(
            {
                "type": "sensor_telemetry",
                "is_simulated": bool(latest.get("is_simulated")),
                "detail": (
                    f"Torque={latest['torque_nm']} Nm, Speed={latest['rotational_speed_rpm']} rpm, "
                    f"ToolWear={latest['tool_wear_min']} min, AirTemp={latest['air_temperature_k']} K, "
                    f"ProcTemp={latest['process_temperature_k']} K"
                ),
            }
        )
    if ml.get("available"):
        supporting_evidence.append(
            {
                "type": "ml_prediction",
                "detail": f"Failure probability {ml['failure_probability']:.3f} ({ml.get('algorithm')}); {ml.get('explanation_summary')}",
            }
        )
    for chunk in rag_results[:4]:
        supporting_evidence.append(
            {
                "type": "documentation_citation",
                "document_name": chunk.get("document_name"),
                "page_number": chunk.get("page_number"),
                "chunk_id": chunk.get("chunk_id"),
                "excerpt": chunk.get("content", "")[:200],
            }
        )

    has_docs = len(rag_results) > 0
    has_telemetry = latest is not None
    evidence_sufficient = has_docs and has_telemetry

    limitations = None
    if not has_docs and not has_telemetry:
        limitations = "Insufficient evidence: neither telemetry readings nor indexed technical manuals were found."
    elif not has_docs:
        limitations = (
            "Limited documentary evidence: no matching manuals or SOPs are indexed in the Knowledge Base. "
            "Upload relevant equipment manuals for citation-backed inspection steps."
        )
    elif not has_telemetry:
        limitations = "Limited telemetry evidence: no sensor readings exist for this machine."

    ws_manager.broadcast_sync(
        "investigation_progress",
        {
            "investigation_id": state.get("investigation_id"),
            "machine_id": state.get("machine_id"),
            "node": "evidence_validation",
            "status": "running",
        },
    )

    return {
        "supporting_evidence": supporting_evidence,
        "evidence_sufficient": evidence_sufficient,
        "limitations": limitations,
        "node_history": history,
    }
