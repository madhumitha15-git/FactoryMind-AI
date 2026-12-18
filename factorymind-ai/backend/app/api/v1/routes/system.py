from fastapi import APIRouter, Depends
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, rate_limit_dependency, require_roles
from app.core.redis_client import redis_manager
from app.core.security import UserRole
from app.db.session import get_db
from app.ml.inference.anomaly_detector import anomaly_detector
from app.ml.inference.predictor import failure_predictor
from app.models.audit import AuditLog
from app.models.user import User
from app.schemas.prediction import DashboardOverviewResponse
from app.services.prediction_service import get_dashboard_overview

router = APIRouter(tags=["System & Dashboard"])


@router.get("/health")
def health_check() -> dict:
    return {"status": "ok", "service": "FactoryMind AI"}


@router.get("/health/ready")
def readiness_check(db: Session = Depends(get_db)) -> dict:
    db_ok = False
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False

    return {
        "status": "ready" if db_ok else "degraded",
        "database": "connected" if db_ok else "error",
        "redis": "connected" if redis_manager.ping() else "unavailable",
        "ml_failure_model_ready": failure_predictor.is_ready(),
        "ml_anomaly_model_ready": anomaly_detector.is_ready(),
    }


@router.get(
    "/dashboard/overview",
    response_model=DashboardOverviewResponse,
    dependencies=[Depends(rate_limit_dependency)],
)
def dashboard_overview(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_dashboard_overview(db, current_user)


@router.get(
    "/audit-logs",
    dependencies=[Depends(rate_limit_dependency)],
)
def get_audit_logs(
    limit: int = 50,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles([UserRole.ADMIN])),
):
    logs = (
        db.execute(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(min(limit, 200)))
        .scalars()
        .all()
    )
    return [
        {
            "id": entry.id,
            "user_id": entry.user_id,
            "factory_id": entry.factory_id,
            "action": entry.action,
            "resource_type": entry.resource_type,
            "resource_id": entry.resource_id,
            "details": entry.details,
            "created_at": entry.created_at,
        }
        for entry in logs
    ]
