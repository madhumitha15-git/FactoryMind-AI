
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, rate_limit_dependency
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.investigation import MaintenancePlanResponse
from app.schemas.maintenance import MaintenanceRecordCreate, MaintenanceRecordResponse
from app.services.maintenance_service import (
    create_maintenance_record,
    list_maintenance_plans,
    list_maintenance_records,
)

router = APIRouter(
    prefix="/maintenance",
    tags=["Maintenance Management"],
    dependencies=[Depends(rate_limit_dependency)],
)


@router.post("/records", response_model=MaintenanceRecordResponse, status_code=status.HTTP_201_CREATED)
def add_maintenance_record(
    payload: MaintenanceRecordCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return create_maintenance_record(db, payload, current_user)


@router.get("/records", response_model=PaginatedResponse[MaintenanceRecordResponse])
def get_maintenance_records(
    machine_id: int | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return list_maintenance_records(db, current_user, machine_id=machine_id, page=page, page_size=page_size)


@router.get("/plans", response_model=PaginatedResponse[MaintenancePlanResponse])
def get_maintenance_plans(
    machine_id: int | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return list_maintenance_plans(db, current_user, machine_id=machine_id, page=page, page_size=page_size)
