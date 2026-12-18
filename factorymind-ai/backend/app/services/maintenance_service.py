
from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.core.security import UserRole
from app.models.factory import Factory
from app.models.maintenance import MaintenancePlan, MaintenanceRecord
from app.models.user import User
from app.schemas.maintenance import MaintenanceRecordCreate
from app.services.audit_service import record_audit_log
from app.services.machine_service import get_machine_or_404
from app.utils.pagination import paginate_query


def create_maintenance_record(
    db: Session,
    payload: MaintenanceRecordCreate,
    user: User,
) -> MaintenanceRecord:
    if user.role == UserRole.VIEWER.value:
        raise AppError("Viewers cannot create maintenance records.", status.HTTP_403_FORBIDDEN)

    machine = get_machine_or_404(db, payload.machine_id, user)
    if payload.plan_id is not None:
        plan = db.execute(
            select(MaintenancePlan).where(
                MaintenancePlan.id == payload.plan_id,
                MaintenancePlan.machine_id == machine.id,
            )
        ).scalar_one_or_none()
        if not plan:
            raise AppError("Maintenance plan not found for this machine.", status.HTTP_404_NOT_FOUND)
        if payload.outcome == "completed":
            plan.status = "completed"

    rec = MaintenanceRecord(
        machine_id=machine.id,
        factory_id=machine.factory_id,
        plan_id=payload.plan_id,
        performed_by_id=user.id,
        maintenance_type=payload.maintenance_type,
        title=payload.title.strip(),
        description=payload.description.strip(),
        actions_taken=payload.actions_taken,
        parts_replaced=payload.parts_replaced,
        outcome=payload.outcome,
        downtime_hours=payload.downtime_hours,
        cost=payload.cost,
    )
    db.add(rec)
    db.flush()

    record_audit_log(
        db,
        action="maintenance.record_create",
        resource_type="maintenance_record",
        resource_id=rec.id,
        user_id=user.id,
        factory_id=machine.factory_id,
        details={"machine_id": machine.id, "title": rec.title},
    )
    db.commit()
    db.refresh(rec)
    return rec


def list_maintenance_records(
    db: Session,
    user: User,
    machine_id: int | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    stmt = (
        select(MaintenanceRecord)
        .join(Factory, Factory.id == MaintenanceRecord.factory_id)
        .order_by(MaintenanceRecord.performed_at.desc())
    )
    if user.role != UserRole.ADMIN.value:
        stmt = stmt.where((Factory.owner_id == user.id) | (Factory.is_shared.is_(True)))
    if machine_id is not None:
        stmt = stmt.where(MaintenanceRecord.machine_id == machine_id)
    return paginate_query(db, stmt, page=page, page_size=page_size)


def list_maintenance_plans(
    db: Session,
    user: User,
    machine_id: int | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    stmt = (
        select(MaintenancePlan)
        .join(Factory, Factory.id == MaintenancePlan.factory_id)
        .order_by(MaintenancePlan.created_at.desc())
    )
    if user.role != UserRole.ADMIN.value:
        stmt = stmt.where((Factory.owner_id == user.id) | (Factory.is_shared.is_(True)))
    if machine_id is not None:
        stmt = stmt.where(MaintenancePlan.machine_id == machine_id)
    return paginate_query(db, stmt, page=page, page_size=page_size)
