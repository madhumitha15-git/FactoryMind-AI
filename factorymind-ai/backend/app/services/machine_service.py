from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.core.redis_client import redis_manager
from app.core.security import UserRole
from app.models.factory import Factory
from app.models.investigation import InvestigationReport
from app.models.machine import Machine, SensorReading
from app.models.maintenance import MaintenanceRecord
from app.models.prediction import AnomalyEvent, PredictionResult
from app.models.user import User
from app.schemas.machine import MachineCreate, MachineUpdate
from app.services.audit_service import record_audit_log
from app.services.factory_service import get_factory_or_404, user_can_access_factory
from app.utils.pagination import paginate_query


def get_machine_or_404(db: Session, machine_id: int, user: User) -> Machine:
    machine = db.execute(select(Machine).where(Machine.id == machine_id)).scalar_one_or_none()
    if not machine:
        raise AppError("Machine not found.", status.HTTP_404_NOT_FOUND, "machine_not_found")
    factory = db.execute(select(Factory).where(Factory.id == machine.factory_id)).scalar_one_or_none()
    if not factory or not user_can_access_factory(user, factory):
        raise AppError(
            "You do not have permission to access this machine.",
            status.HTTP_403_FORBIDDEN,
            "machine_access_denied",
        )
    return machine


def create_machine(db: Session, payload: MachineCreate, user: User) -> Machine:
    if user.role == UserRole.VIEWER.value:
        raise AppError("Viewers cannot register machines.", status.HTTP_403_FORBIDDEN)

    factory = get_factory_or_404(db, payload.factory_id, user)
    existing = db.execute(
        select(Machine).where(Machine.machine_code == payload.machine_code.upper())
    ).scalar_one_or_none()
    if existing:
        raise AppError(
            f"Machine code '{payload.machine_code}' already exists.",
            status.HTTP_409_CONFLICT,
        )

    machine = Machine(
        machine_code=payload.machine_code.strip().upper(),
        name=payload.name.strip(),
        factory_id=factory.id,
        machine_type=payload.machine_type.strip(),
        description=payload.description,
        installation_date=payload.installation_date,
        status=payload.status,
        metadata_json=payload.metadata_json,
    )
    db.add(machine)
    db.flush()

    record_audit_log(
        db,
        action="machine.create",
        resource_type="machine",
        resource_id=machine.id,
        user_id=user.id,
        factory_id=factory.id,
        details={"machine_code": machine.machine_code, "machine_type": machine.machine_type},
    )
    db.commit()
    db.refresh(machine)
    redis_manager.cache_delete_prefix("dashboard:")
    return machine


def list_machines(
    db: Session,
    user: User,
    factory_id: int | None = None,
    status_filter: str | None = None,
    risk_level: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    stmt = select(Machine).join(Factory, Factory.id == Machine.factory_id).order_by(Machine.id.asc())
    if user.role != UserRole.ADMIN.value:
        stmt = stmt.where((Factory.owner_id == user.id) | (Factory.is_shared.is_(True)))
    if factory_id is not None:
        stmt = stmt.where(Machine.factory_id == factory_id)
    if status_filter:
        stmt = stmt.where(Machine.status == status_filter)
    if risk_level:
        stmt = stmt.where(Machine.risk_level == risk_level)
    return paginate_query(db, stmt, page=page, page_size=page_size)


def update_machine(db: Session, machine_id: int, payload: MachineUpdate, user: User) -> Machine:
    if user.role == UserRole.VIEWER.value:
        raise AppError("Viewers cannot update machines.", status.HTTP_403_FORBIDDEN)
    machine = get_machine_or_404(db, machine_id, user)

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(machine, field, value)

    record_audit_log(
        db,
        action="machine.update",
        resource_type="machine",
        resource_id=machine.id,
        user_id=user.id,
        factory_id=machine.factory_id,
    )
    db.commit()
    db.refresh(machine)
    redis_manager.cache_delete_prefix("dashboard:")
    return machine


def get_machine_history(db: Session, machine_id: int, user: User, limit: int = 50) -> dict:
    machine = get_machine_or_404(db, machine_id, user)

    readings = (
        db.execute(
            select(SensorReading)
            .where(SensorReading.machine_id == machine.id)
            .order_by(SensorReading.id.desc())
            .limit(limit)
        )
        .scalars()
        .all()
    )
    predictions = (
        db.execute(
            select(PredictionResult)
            .where(PredictionResult.machine_id == machine.id)
            .order_by(PredictionResult.created_at.desc())
            .limit(20)
        )
        .scalars()
        .all()
    )
    anomalies = (
        db.execute(
            select(AnomalyEvent)
            .where(AnomalyEvent.machine_id == machine.id)
            .order_by(AnomalyEvent.detected_at.desc())
            .limit(20)
        )
        .scalars()
        .all()
    )
    maintenance = (
        db.execute(
            select(MaintenanceRecord)
            .where(MaintenanceRecord.machine_id == machine.id)
            .order_by(MaintenanceRecord.performed_at.desc())
            .limit(20)
        )
        .scalars()
        .all()
    )
    investigations = (
        db.execute(
            select(InvestigationReport)
            .where(InvestigationReport.machine_id == machine.id)
            .order_by(InvestigationReport.created_at.desc())
            .limit(20)
        )
        .scalars()
        .all()
    )

    return {
        "machine": machine,
        "sensor_readings": readings,
        "recent_predictions": [
            {
                "id": p.id,
                "failure_probability": p.failure_probability,
                "predicted_failure": p.predicted_failure,
                "risk_level": p.risk_level,
                "health_score": p.health_score,
                "top_features": p.top_features,
                "is_simulated": p.is_simulated,
                "created_at": p.created_at,
            }
            for p in predictions
        ],
        "recent_anomalies": [
            {
                "id": a.id,
                "anomaly_score": a.anomaly_score,
                "is_anomaly": a.is_anomaly,
                "severity": a.severity,
                "unusual_sensors": a.unusual_sensors,
                "explanation": a.explanation,
                "is_simulated": a.is_simulated,
                "detected_at": a.detected_at,
            }
            for a in anomalies
        ],
        "maintenance_records": [
            {
                "id": m.id,
                "title": m.title,
                "maintenance_type": m.maintenance_type,
                "outcome": m.outcome,
                "performed_at": m.performed_at,
            }
            for m in maintenance
        ],
        "investigations": [
            {
                "id": i.id,
                "trigger_reason": i.trigger_reason,
                "status": i.status,
                "risk_level": i.risk_level,
                "created_at": i.created_at,
            }
            for i in investigations
        ],
    }
