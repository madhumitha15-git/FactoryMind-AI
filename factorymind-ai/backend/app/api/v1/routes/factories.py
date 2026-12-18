from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, rate_limit_dependency
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.factory import FactoryCreate, FactoryResponse, FactoryUpdate
from app.services.factory_service import (
    compute_factory_stats,
    create_factory,
    delete_factory,
    get_factory_or_404,
    list_factories,
    update_factory,
)

router = APIRouter(prefix="/factories", tags=["Factories"], dependencies=[Depends(rate_limit_dependency)])


@router.post("", response_model=FactoryResponse, status_code=status.HTTP_201_CREATED)
def create_factory_endpoint(
    payload: FactoryCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    factory = create_factory(db, payload, current_user)
    resp = FactoryResponse.model_validate(factory)
    resp.stats = compute_factory_stats(db, factory.id)
    return resp


@router.get("", response_model=PaginatedResponse[FactoryResponse])
def list_factories_endpoint(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = list_factories(db, current_user, page=page, page_size=page_size)
    enriched = []
    for f in result["items"]:
        item = FactoryResponse.model_validate(f)
        item.stats = compute_factory_stats(db, f.id)
        enriched.append(item)
    result["items"] = enriched
    return result


@router.get("/{factory_id}", response_model=FactoryResponse)
def get_factory_endpoint(
    factory_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    factory = get_factory_or_404(db, factory_id, current_user)
    resp = FactoryResponse.model_validate(factory)
    resp.stats = compute_factory_stats(db, factory.id)
    return resp


@router.put("/{factory_id}", response_model=FactoryResponse)
def update_factory_endpoint(
    factory_id: int,
    payload: FactoryUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    factory = update_factory(db, factory_id, payload, current_user)
    resp = FactoryResponse.model_validate(factory)
    resp.stats = compute_factory_stats(db, factory.id)
    return resp


@router.delete("/{factory_id}", response_model=MessageResponse)
def delete_factory_endpoint(
    factory_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    delete_factory(db, factory_id, current_user)
    return MessageResponse(message="Factory deleted successfully.")
