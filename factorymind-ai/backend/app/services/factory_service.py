from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.core.redis_client import redis_manager
from app.core.security import UserRole
from app.models.factory import Factory
from app.models.investigation import ApprovalRequest
from app.models.machine import Machine
from app.models.prediction import AnomalyEvent
from app.models.user import User
from app.schemas.factory import FactoryCreate, FactoryStatsResponse, FactoryUpdate
from app.services.audit_service import record_audit_log
from app.utils.pagination import paginate_query


def user_can_access_factory(user: User, factory: Factory) -> bool:
    """Enforce factory-level access control: Admins see all; others see owned or shared factories."""
    if user.role == UserRole.ADMIN.value:
        return True
    return factory.owner_id == user.id or factory.is_shared


def get_factory_or_404(db: Session, factory_id: int, user: User) -> Factory:
    factory = db.execute(select(Factory).where(Factory.id == factory_id)).scalar_one_or_none()
    if not factory:
        raise AppError("Factory not found.", status.HTTP_404_NOT_FOUND, "factory_not_found")
    if not user_can_access_factory(user, factory):
        raise AppError(
            "You do not have permission to access this factory.",
            status.HTTP_403_FORBIDDEN,
            "factory_access_denied",
        )
    return factory


def compute_factory_stats(db: Session, factory_id: int) -> FactoryStatsResponse:
    machines = db.execute(select(Machine).where(Machine.factory_id == factory_id)).scalars().all()
    total = len(machines)
    counts = {
        "operational": 0,
        "warning": 0,
        "critical": 0,
        "under_maintenance": 0,
        "offline": 0,
    }
    for m in machines:
        counts[m.status] = counts.get(m.status, 0) + 1

    avg_health = round(sum(m.health_score for m in machines) / total, 2) if total else 100.0
    machine_ids = [m.id for m in machines]

    active_anomalies = 0
    if machine_ids:
        active_anomalies = int(
            db.execute(
                select(func.count(AnomalyEvent.id)).where(
                    AnomalyEvent.machine_id.in_(machine_ids),
                    AnomalyEvent.is_anomaly.is_(True),
                    AnomalyEvent.acknowledged.is_(False),
                )
            ).scalar_one()
            or 0
        )

    from app.models.investigation import InvestigationReport

    pending_approvals = int(
        db.execute(
            select(func.count(ApprovalRequest.id))
            .join(InvestigationReport, InvestigationReport.id == ApprovalRequest.investigation_id)
            .where(
                InvestigationReport.factory_id == factory_id,
                ApprovalRequest.status == "pending",
            )
        ).scalar_one()
        or 0
    )

    return FactoryStatsResponse(
        total_machines=total,
        operational_machines=counts["operational"],
        warning_machines=counts["warning"],
        critical_machines=counts["critical"],
        under_maintenance_machines=counts["under_maintenance"],
        offline_machines=counts["offline"],
        avg_health_score=avg_health,
        active_anomalies=active_anomalies,
        pending_approvals=pending_approvals,
    )


def create_factory(db: Session, payload: FactoryCreate, user: User) -> Factory:
    if user.role == UserRole.VIEWER.value:
        raise AppError("Viewers cannot create factories.", status.HTTP_403_FORBIDDEN, "forbidden")

    existing = db.execute(select(Factory).where(Factory.code == payload.code)).scalar_one_or_none()
    if existing:
        raise AppError(f"Factory code '{payload.code}' already exists.", status.HTTP_409_CONFLICT)

    factory = Factory(
        name=payload.name.strip(),
        code=payload.code.strip().upper(),
        location=payload.location,
        industry_type=payload.industry_type,
        description=payload.description,
        owner_id=user.id,
        is_shared=payload.is_shared,
        metadata_json=payload.metadata_json,
    )
    db.add(factory)
    db.flush()

    record_audit_log(
        db,
        action="factory.create",
        resource_type="factory",
        resource_id=factory.id,
        user_id=user.id,
        factory_id=factory.id,
        details={"code": factory.code, "name": factory.name},
    )
    db.commit()
    db.refresh(factory)
    redis_manager.cache_delete_prefix("dashboard:")
    return factory


def list_factories(db: Session, user: User, page: int = 1, page_size: int = 20) -> dict:
    stmt = select(Factory).order_by(Factory.created_at.desc())
    if user.role != UserRole.ADMIN.value:
        stmt = stmt.where((Factory.owner_id == user.id) | (Factory.is_shared.is_(True)))
    return paginate_query(db, stmt, page=page, page_size=page_size)


def update_factory(db: Session, factory_id: int, payload: FactoryUpdate, user: User) -> Factory:
    if user.role == UserRole.VIEWER.value:
        raise AppError("Viewers cannot modify factories.", status.HTTP_403_FORBIDDEN)
    factory = get_factory_or_404(db, factory_id, user)
    if user.role != UserRole.ADMIN.value and factory.owner_id != user.id:
        raise AppError("Only the factory owner or admin can update this factory.", status.HTTP_403_FORBIDDEN)

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(factory, field, value)

    record_audit_log(
        db,
        action="factory.update",
        resource_type="factory",
        resource_id=factory.id,
        user_id=user.id,
        factory_id=factory.id,
    )
    db.commit()
    db.refresh(factory)
    redis_manager.cache_delete_prefix("dashboard:")
    return factory


def delete_factory(db: Session, factory_id: int, user: User) -> None:
    factory = get_factory_or_404(db, factory_id, user)
    if user.role != UserRole.ADMIN.value and factory.owner_id != user.id:
        raise AppError("Only the factory owner or an admin can delete a factory.", status.HTTP_403_FORBIDDEN)

    record_audit_log(
        db,
        action="factory.delete",
        resource_type="factory",
        resource_id=factory.id,
        user_id=user.id,
        details={"code": factory.code},
    )
    db.delete(factory)
    db.commit()
    redis_manager.cache_delete_prefix("dashboard:")
