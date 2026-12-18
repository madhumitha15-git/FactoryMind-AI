from datetime import UTC, datetime

from sqlalchemy import select

from app.agents.state.investigation_state import InvestigationState
from app.db import session as db_session
from app.models.investigation import ApprovalRequest, InvestigationReport
from app.models.maintenance import MaintenancePlan
from app.services.audit_service import record_audit_log
from app.websocket.manager import ws_manager


def _extract_tools_from_docs(rag_results: list[dict]) -> list[str]:
    """Extract tools/parts ONLY when explicitly supported by retrieved documentation."""
    if not rag_results:
        return []
    known_doc_tools = [
        ("torque wrench", "Calibrated torque wrench (10-100 Nm)"),
        ("dial indicator", "Dial indicator (0.001 mm spindle runout)"),
        ("cutting inserts", "Replacement carbide cutting inserts"),
        ("lubrication oil", "ISO VG 32 spindle bearing lubrication oil"),
        ("infrared pyrometer", "Calibrated infrared pyrometer / RTD probe"),
        ("intake filter", "Replacement cabinet intake filter"),
        ("refractometer", "Coolant refractometer"),
        ("multimeter", "True-RMS clamp multimeter"),
        ("belt tension gauge", "Drive belt tension gauge"),
        ("tool presetter", "Optical/laser tool presetter"),
    ]
    joined = " ".join(r.get("content", "").lower() for r in rag_results)
    tools = [label for kw, label in known_doc_tools if kw in joined]
    return tools


def maintenance_plan_generation_node(state: InvestigationState) -> dict:
    """Node 8: Generate structured maintenance plan and pause for Human-in-the-Loop approval."""
    history = list(state.get("node_history") or [])
    history.append("maintenance_plan_generation")

    risk_level = state.get("risk_level", "medium")
    rag_results = state.get("rag_results") or []
    possible_causes = state.get("possible_causes") or []
    citations = state.get("citations") or []
    anom = state.get("anomaly_output") or {}
    flags_text = " ".join(anom.get("domain_flags", []))

    inspection_steps = [
        "Apply Lockout/Tagout (LOTO) isolation before physical spindle or cabinet inspection.",
        "Review recent sensor telemetry trend and confirm operating load conditions.",
    ]
    maintenance_actions = []

    if "OSF" in flags_text or "torque" in flags_text.lower():
        inspection_steps.append("Measure spindle load current, chuck clamping pressure, and cutting insert wear.")
        maintenance_actions.append("Replace worn cutting inserts and inspect spindle bearing oil-air lubrication.")
    if "HDF" in flags_text or "thermal" in flags_text.lower():
        inspection_steps.append("Measure coolant supply flow (>= 18 L/min) and clean heat exchanger fins.")
        maintenance_actions.append("Clear cooling shroud debris and replace clogged cabinet intake filter.")
    if "PWF" in flags_text or "power" in flags_text.lower():
        inspection_steps.append("Check VFD DC bus voltage, inverter fault log, and drive belt tension.")
        maintenance_actions.append("Adjust drive belt tension or verify motor coupling alignment.")
    if "TWF" in flags_text or "wear" in flags_text.lower():
        inspection_steps.append("Inspect tool flank wear and toolholder taper (BT40/HSK-A63).")
        maintenance_actions.append("Replace worn tooling and reset tool wear offset counter.")

    if not maintenance_actions:
        maintenance_actions.append(
            "Conduct scheduled preventive inspection based on sensor baseline and manufacturer SOP."
        )

    urgency_map = {"critical": "immediate", "high": "high", "medium": "scheduled", "low": "routine"}
    urgency = urgency_map.get(risk_level, "scheduled")
    confidence = 0.85 if state.get("evidence_sufficient") else 0.55
    tools_parts = _extract_tools_from_docs(rag_results)

    plan_payload = {
        "machine_id": state["machine_id"],
        "risk_level": risk_level,
        "investigation_summary": state.get("summary", ""),
        "possible_root_causes": possible_causes,
        "supporting_evidence": state.get("supporting_evidence", []),
        "inspection_steps": inspection_steps,
        "maintenance_actions": maintenance_actions,
        "required_tools_parts": tools_parts,
        "urgency": urgency,
        "confidence": confidence,
        "citations": citations,
    }

    # Persist plan & approval request in PostgreSQL and mark report awaiting_approval
    with db_session.SessionLocal() as db:
        report = db.execute(
            select(InvestigationReport).where(InvestigationReport.id == state["investigation_id"])
        ).scalar_one()

        report.status = "awaiting_approval"
        report.risk_level = risk_level
        report.observed_facts = state.get("observed_facts", [])
        report.model_predictions = state.get("model_predictions", {})
        report.possible_causes = possible_causes
        report.confirmed_causes = state.get("confirmed_causes", [])
        report.supporting_evidence = state.get("supporting_evidence", [])
        report.citations = citations
        report.evidence_sufficient = bool(state.get("evidence_sufficient", False))
        report.limitations = state.get("limitations")
        report.summary = state.get("summary")
        report.state_snapshot = {"node_history": history}

        plan = MaintenancePlan(
            investigation_id=report.id,
            machine_id=report.machine_id,
            factory_id=report.factory_id,
            risk_level=risk_level,
            urgency=urgency,
            confidence=confidence,
            summary=state.get("summary", "Generated maintenance plan"),
            inspection_steps=inspection_steps,
            maintenance_actions=maintenance_actions,
            required_tools_parts=tools_parts,
            citations=citations,
            status="pending_approval",
        )
        db.add(plan)
        db.flush()

        approval = ApprovalRequest(
            investigation_id=report.id,
            maintenance_plan_id=plan.id,
            requested_by_id=state.get("user_id"),
            status="pending",
        )
        db.add(approval)
        db.commit()

    ws_manager.broadcast_sync(
        "investigation_progress",
        {
            "investigation_id": state.get("investigation_id"),
            "machine_id": state.get("machine_id"),
            "node": "maintenance_plan_generation",
            "status": "awaiting_approval",
        },
    )

    return {
        "plan_output": plan_payload,
        "status": "awaiting_approval",
        "node_history": history,
    }


def human_approval_node(state: InvestigationState) -> dict:
    """Node 9: Human-in-the-Loop approval gate executed after engineer approves/rejects/modifies."""
    history = list(state.get("node_history") or [])
    history.append("human_approval")
    decision = state.get("approval_decision") or "approved"
    return {
        "status": "approved" if decision in {"approved", "modified"} else "rejected",
        "node_history": history,
    }


def investigation_finalization_node(state: InvestigationState) -> dict:
    """Node 10: Finalize investigation outcome, persist audit log, and notify dashboard."""
    history = list(state.get("node_history") or [])
    history.append("investigation_finalization")
    decision = state.get("approval_decision") or "approved"
    final_status = "completed" if decision in {"approved", "modified"} else "rejected"
    now = datetime.now(UTC)

    with db_session.SessionLocal() as db:
        report = db.execute(
            select(InvestigationReport).where(InvestigationReport.id == state["investigation_id"])
        ).scalar_one()
        plan = db.execute(
            select(MaintenancePlan).where(MaintenancePlan.investigation_id == report.id)
        ).scalar_one_or_none()
        approval = db.execute(
            select(ApprovalRequest).where(ApprovalRequest.investigation_id == report.id)
        ).scalar_one_or_none()

        report.status = final_status
        report.completed_at = now
        report.state_snapshot = {"node_history": history, "decision": decision}

        if plan:
            mods = state.get("modifications") or {}
            if mods.get("inspection_steps"):
                plan.inspection_steps = mods["inspection_steps"]
            if mods.get("maintenance_actions"):
                plan.maintenance_actions = mods["maintenance_actions"]
            if mods.get("urgency"):
                plan.urgency = mods["urgency"]
            plan.status = "approved" if decision in {"approved", "modified"} else "rejected"
            plan.technician_comments = state.get("reviewer_comments")

        if approval:
            approval.status = decision
            approval.reviewed_by_id = state.get("reviewed_by_id")
            approval.reviewer_comments = state.get("reviewer_comments")
            approval.modifications = state.get("modifications")
            approval.reviewed_at = now

        record_audit_log(
            db,
            action=f"investigation.{decision}",
            resource_type="investigation_report",
            resource_id=report.id,
            user_id=state.get("reviewed_by_id"),
            factory_id=report.factory_id,
            details={"decision": decision, "comments": state.get("reviewer_comments")},
        )
        db.commit()

    ws_manager.broadcast_sync(
        "approval_updated",
        {
            "investigation_id": state.get("investigation_id"),
            "machine_id": state.get("machine_id"),
            "status": final_status,
            "decision": decision,
        },
    )

    return {
        "status": final_status,
        "node_history": history,
    }
