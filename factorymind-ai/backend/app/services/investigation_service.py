import uuid
from datetime import UTC, datetime

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.graphs.investigation_graph import investigation_graph
from app.core.exceptions import AppError
from app.core.redis_client import redis_manager
from app.core.security import UserRole
from app.models.factory import Factory
from app.models.investigation import ApprovalRequest, InvestigationReport
from app.models.maintenance import MaintenancePlan
from app.models.user import User
from app.schemas.investigation import (
    ApprovalDecisionRequest,
    InvestigationCreateRequest,
)
from app.services.audit_service import record_audit_log
from app.services.factory_service import get_factory_or_404
from app.services.machine_service import get_machine_or_404
from app.utils.pagination import paginate_query


def start_investigation(
    db: Session,
    payload: InvestigationCreateRequest,
    user: User,
) -> InvestigationReport:
    if user.role == UserRole.VIEWER.value:
        raise AppError("Viewers cannot initiate AI investigations.", status.HTTP_403_FORBIDDEN)

    machine = get_machine_or_404(db, payload.machine_id, user)
    thread_id = f"inv-{machine.id}-{uuid.uuid4().hex[:12]}"

    report = InvestigationReport(
        machine_id=machine.id,
        factory_id=machine.factory_id,
        initiated_by_id=user.id,
        trigger_reason=payload.trigger_reason.strip(),
        user_notes=payload.user_notes,
        status="pending",
        risk_level=machine.risk_level,
        graph_thread_id=thread_id,
    )
    db.add(report)
    db.flush()

    record_audit_log(
        db,
        action="investigation.start",
        resource_type="investigation_report",
        resource_id=report.id,
        user_id=user.id,
        factory_id=machine.factory_id,
        details={"machine_id": machine.id, "thread_id": thread_id},
    )
    db.commit()
    db.refresh(report)

    config = {"configurable": {"thread_id": thread_id}}
    initial_state = {
        "investigation_id": report.id,
        "thread_id": thread_id,
        "machine_id": machine.id,
        "factory_id": machine.factory_id,
        "user_id": user.id,
        "trigger_reason": report.trigger_reason,
        "user_notes": report.user_notes,
    }

    try:
        investigation_graph.invoke(initial_state, config=config)
        redis_manager.cache_set(
            f"workflow:{thread_id}",
            {"investigation_id": report.id, "status": "awaiting_approval"},
            ttl_seconds=86400,
        )
    except Exception as exc:
        report.status = "failed"
        report.error_message = str(exc)
        db.commit()
        raise AppError(f"Investigation workflow failed: {exc}", 500, "workflow_error") from exc

    db.expire_all()
    refreshed = db.execute(
        select(InvestigationReport).where(InvestigationReport.id == report.id)
    ).scalar_one()
    redis_manager.cache_delete_prefix("dashboard:")
    return refreshed


def decide_investigation_approval(
    db: Session,
    investigation_id: int,
    decision: str,  # "approved" or "rejected"
    payload: ApprovalDecisionRequest,
    user: User,
) -> InvestigationReport:
    if user.role == UserRole.VIEWER.value:
        raise AppError("Viewers cannot approve or reject maintenance plans.", status.HTTP_403_FORBIDDEN)

    report = get_investigation_or_404(db, investigation_id, user)
    if report.status != "awaiting_approval":
        raise AppError(
            f"Investigation is in status '{report.status}' and cannot be {decision}.",
            status.HTTP_400_BAD_REQUEST,
        )

    modifications: dict = {}
    if payload.modified_inspection_steps:
        modifications["inspection_steps"] = payload.modified_inspection_steps
    if payload.modified_maintenance_actions:
        modifications["maintenance_actions"] = payload.modified_maintenance_actions
    if payload.modified_urgency:
        modifications["urgency"] = payload.modified_urgency

    effective_decision = "modified" if (decision == "approved" and modifications) else decision

    config = {"configurable": {"thread_id": report.graph_thread_id}}
    snapshot = investigation_graph.get_state(config)
    if snapshot and snapshot.values:
        # Resume interrupted LangGraph workflow from human_approval node
        investigation_graph.update_state(
            config,
            {
                "approval_decision": effective_decision,
                "reviewer_comments": payload.comments,
                "modifications": modifications or None,
                "reviewed_by_id": user.id,
            },
        )
        investigation_graph.invoke(None, config=config)
    else:
        # Fallback if memory checkpointer was cleared across process restart
        now = datetime.now(UTC)
        report.status = "completed" if decision == "approved" else "rejected"
        report.completed_at = now
        plan = db.execute(
            select(MaintenancePlan).where(MaintenancePlan.investigation_id == report.id)
        ).scalar_one_or_none()
        approval = db.execute(
            select(ApprovalRequest).where(ApprovalRequest.investigation_id == report.id)
        ).scalar_one_or_none()
        if plan:
            if modifications.get("inspection_steps"):
                plan.inspection_steps = modifications["inspection_steps"]
            if modifications.get("maintenance_actions"):
                plan.maintenance_actions = modifications["maintenance_actions"]
            if modifications.get("urgency"):
                plan.urgency = modifications["urgency"]
            plan.status = "approved" if decision == "approved" else "rejected"
            plan.technician_comments = payload.comments
        if approval:
            approval.status = effective_decision
            approval.reviewed_by_id = user.id
            approval.reviewer_comments = payload.comments
            approval.modifications = modifications or None
            approval.reviewed_at = now
        db.commit()

    db.expire_all()
    redis_manager.cache_delete_prefix("dashboard:")
    return db.execute(
        select(InvestigationReport).where(InvestigationReport.id == investigation_id)
    ).scalar_one()


def get_investigation_or_404(db: Session, investigation_id: int, user: User) -> InvestigationReport:
    report = db.execute(
        select(InvestigationReport).where(InvestigationReport.id == investigation_id)
    ).scalar_one_or_none()
    if not report:
        raise AppError("Investigation report not found.", status.HTTP_404_NOT_FOUND)
    get_factory_or_404(db, report.factory_id, user)
    return report


def attach_plan_and_approval(db: Session, report: InvestigationReport) -> dict:
    plan = db.execute(
        select(MaintenancePlan).where(MaintenancePlan.investigation_id == report.id)
    ).scalar_one_or_none()
    approval = db.execute(
        select(ApprovalRequest).where(ApprovalRequest.investigation_id == report.id)
    ).scalar_one_or_none()
    return {"report": report, "plan": plan, "approval": approval}


def list_investigations(
    db: Session,
    user: User,
    machine_id: int | None = None,
    status_filter: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    stmt = (
        select(InvestigationReport)
        .join(Factory, Factory.id == InvestigationReport.factory_id)
        .order_by(InvestigationReport.created_at.desc())
    )
    if user.role != UserRole.ADMIN.value:
        stmt = stmt.where((Factory.owner_id == user.id) | (Factory.is_shared.is_(True)))
    if machine_id is not None:
        stmt = stmt.where(InvestigationReport.machine_id == machine_id)
    if status_filter:
        stmt = stmt.where(InvestigationReport.status == status_filter)
    return paginate_query(db, stmt, page=page, page_size=page_size)
