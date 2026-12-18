
from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, rate_limit_dependency
from app.db.session import get_db
from app.models.user import User
from app.rag.generation.rag_service import rag_service
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.knowledge import (
    KnowledgeDocumentResponse,
    KnowledgeSearchRequest,
    KnowledgeSearchResponse,
)
from app.services.factory_service import get_factory_or_404
from app.services.knowledge_service import (
    delete_knowledge_document,
    get_allowed_factory_ids_for_user,
    ingest_knowledge_document,
    list_knowledge_documents,
)
from app.utils.files import read_and_validate_upload

router = APIRouter(
    prefix="/knowledge",
    tags=["Hybrid RAG Knowledge Base"],
    dependencies=[Depends(rate_limit_dependency)],
)


@router.post("/upload", response_model=KnowledgeDocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_knowledge_document(
    title: str = Form(...),
    factory_id: int | None = Form(default=None),
    machine_type: str | None = Form(default=None),
    document_version: str = Form(default="1.0"),
    source: str = Form(default="manual_upload"),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    content, ext, _ = await read_and_validate_upload(
        file, allowed_extensions={".pdf", ".docx", ".txt", ".md"}
    )
    return ingest_knowledge_document(
        db=db,
        title=title,
        filename=file.filename or f"document{ext}",
        file_bytes=content,
        ext=ext,
        user=current_user,
        factory_id=factory_id,
        machine_type=machine_type,
        document_version=document_version,
        source=source,
    )


@router.get("/documents", response_model=PaginatedResponse[KnowledgeDocumentResponse])
def get_knowledge_documents(
    factory_id: int | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return list_knowledge_documents(db, current_user, factory_id=factory_id, page=page, page_size=page_size)


@router.delete("/documents/{document_id}", response_model=MessageResponse)
def remove_knowledge_document(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    delete_knowledge_document(db, document_id, current_user)
    return MessageResponse(message="Knowledge document deleted and de-indexed.")


@router.post("/search", response_model=KnowledgeSearchResponse)
def search_knowledge_base(
    payload: KnowledgeSearchRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if payload.factory_id is not None:
        get_factory_or_404(db, payload.factory_id, current_user)
    allowed_ids = get_allowed_factory_ids_for_user(db, current_user)
    return rag_service.query(
        query=payload.query,
        top_k=payload.top_k,
        factory_id=payload.factory_id,
        machine_type=payload.machine_type,
        allowed_factory_ids=allowed_ids,
        generate_answer=payload.generate_answer,
    )
