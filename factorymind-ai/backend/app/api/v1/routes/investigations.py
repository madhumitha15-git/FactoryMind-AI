
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, rate_limit_dependency
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.investigation import (
    ApprovalDecisionRequest,
    ApprovalRequestResponse,
    InvestigationCreateRequest,
    InvestigationResponse,
    MaintenancePlanResponse,
)
from app.services.investigation_service import (
    attach_plan_and_approval,
    decide_investigation_approval,
    get_investigation_or_404,
    list_investigations,
    start_investigation,
)

router = APIRouter(
    prefix="/investigations",
    tags=["AI Investigations"],
    dependencies=[Depends(rate_limit_dependency)],
)


def _serialize_investigation(db: Session, report) -> InvestigationResponse:
    bundle = attach_plan_and_approval(db, report)
    resp = InvestigationResponse.model_validate(report)
    if bundle["plan"]:
        resp.maintenance_plan = MaintenancePlanResponse.model_validate(bundle["plan"])
    if bundle["approval"]:
        resp.approval_request = ApprovalRequestResponse.model_validate(bundle["approval"])
    return resp


@router.post("", response_model=InvestigationResponse, status_code=status.HTTP_201_CREATED)
def create_investigation_endpoint(
    payload: InvestigationCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    report = start_investigation(db, payload, current_user)
    return _serialize_investigation(db, report)


@router.get("", response_model=PaginatedResponse[InvestigationResponse])
def list_investigations_endpoint(
    machine_id: int | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    res = list_investigations(
        db, current_user, machine_id=machine_id, status_filter=status_filter, page=page, page_size=page_size
    )
    res["items"] = [_serialize_investigation(db, item) for item in res["items"]]
    return res


@router.get("/{investigation_id}", response_model=InvestigationResponse)
def get_investigation_endpoint(
    investigation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    report = get_investigation_or_404(db, investigation_id, current_user)
    return _serialize_investigation(db, report)


@router.post("/{investigation_id}/approve", response_model=InvestigationResponse)
def approve_investigation_endpoint(
    investigation_id: int,
    payload: ApprovalDecisionRequest = ApprovalDecisionRequest(),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    report = decide_investigation_approval(db, investigation_id, "approved", payload, current_user)
    return _serialize_investigation(db, report)


@router.post("/{investigation_id}/reject", response_model=InvestigationResponse)
def reject_investigation_endpoint(
    investigation_id: int,
    payload: ApprovalDecisionRequest = ApprovalDecisionRequest(),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    report = decide_investigation_approval(db, investigation_id, "rejected", payload, current_user)
    return _serialize_investigation(db, report)
