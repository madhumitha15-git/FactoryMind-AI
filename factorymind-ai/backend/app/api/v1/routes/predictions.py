
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, rate_limit_dependency
from app.core.security import UserRole
from app.db.session import get_db
from app.ml.inference.predictor import failure_predictor
from app.models.factory import Factory
from app.models.machine import Machine
from app.models.prediction import AnomalyEvent
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.prediction import (
    AnomalyDetectionRequest,
    AnomalyEventResponse,
    FailurePredictionRequest,
    FailurePredictionResponse,
    MLModelVersionResponse,
)
from app.services.prediction_service import (
    list_models,
    list_predictions,
    run_anomaly_detection,
    run_failure_prediction,
)
from app.utils.pagination import paginate_query

router = APIRouter(tags=["ML Predictions & Models"], dependencies=[Depends(rate_limit_dependency)])


@router.post("/predictions/failure", response_model=FailurePredictionResponse)
def predict_failure(
    payload: FailurePredictionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return run_failure_prediction(db, payload, current_user)


@router.post("/predictions/anomaly", response_model=AnomalyEventResponse)
def detect_anomaly(
    payload: AnomalyDetectionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return run_anomaly_detection(db, payload, current_user)


@router.get("/predictions", response_model=PaginatedResponse[FailurePredictionResponse])
def get_predictions(
    machine_id: int | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return list_predictions(db, current_user, machine_id=machine_id, page=page, page_size=page_size)


@router.get("/predictions/anomalies", response_model=PaginatedResponse[AnomalyEventResponse])
def get_anomalies(
    machine_id: int | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = (
        select(AnomalyEvent)
        .join(Machine, Machine.id == AnomalyEvent.machine_id)
        .join(Factory, Factory.id == Machine.factory_id)
        .order_by(AnomalyEvent.detected_at.desc())
    )
    if current_user.role != UserRole.ADMIN.value:
        stmt = stmt.where((Factory.owner_id == current_user.id) | (Factory.is_shared.is_(True)))
    if machine_id is not None:
        stmt = stmt.where(AnomalyEvent.machine_id == machine_id)
    return paginate_query(db, stmt, page=page, page_size=page_size)


@router.get("/predictions/global-shap")
def get_global_shap(_: User = Depends(get_current_user)):
    if not failure_predictor.is_ready():
        return {"available": False, "features": []}
    return {"available": True, "features": failure_predictor.get_global_importance()}


@router.get("/models", response_model=list[MLModelVersionResponse])
def get_models(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    return list_models(db)
