
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, rate_limit_dependency
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.machine import (
    MachineCreate,
    MachineHealthResponse,
    MachineHistoryResponse,
    MachineResponse,
    MachineUpdate,
)
from app.services.machine_service import (
    create_machine,
    get_machine_history,
    get_machine_or_404,
    list_machines,
    update_machine,
)
from app.services.prediction_service import get_machine_health_assessment

router = APIRouter(prefix="/machines", tags=["Machines"], dependencies=[Depends(rate_limit_dependency)])


@router.post("", response_model=MachineResponse, status_code=status.HTTP_201_CREATED)
def create_machine_endpoint(
    payload: MachineCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return create_machine(db, payload, current_user)


@router.get("", response_model=PaginatedResponse[MachineResponse])
def list_machines_endpoint(
    factory_id: int | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    risk_level: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return list_machines(
        db,
        current_user,
        factory_id=factory_id,
        status_filter=status_filter,
        risk_level=risk_level,
        page=page,
        page_size=page_size,
    )


@router.get("/{machine_id}", response_model=MachineResponse)
def get_machine_endpoint(
    machine_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_machine_or_404(db, machine_id, current_user)


@router.put("/{machine_id}", response_model=MachineResponse)
def update_machine_endpoint(
    machine_id: int,
    payload: MachineUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return update_machine(db, machine_id, payload, current_user)


@router.get("/{machine_id}/health", response_model=MachineHealthResponse)
def get_machine_health_endpoint(
    machine_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_machine_health_assessment(db, machine_id, current_user)


@router.get("/{machine_id}/history", response_model=MachineHistoryResponse)
def get_machine_history_endpoint(
    machine_id: int,
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_machine_history(db, machine_id, current_user, limit=limit)
