from datetime import UTC, datetime
from pathlib import Path

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AppError
from app.core.security import UserRole
from app.models.factory import Factory
from app.models.knowledge import KnowledgeDocument
from app.models.user import User
from app.rag.ingestion.chunker import chunk_extracted_pages
from app.rag.ingestion.extractor import extract_text_from_file
from app.rag.retrieval.bm25_store import bm25_store
from app.rag.retrieval.embeddings import embedding_provider
from app.rag.retrieval.qdrant_store import qdrant_store
from app.services.audit_service import record_audit_log
from app.services.factory_service import get_factory_or_404, user_can_access_factory
from app.utils.pagination import paginate_query


def ingest_knowledge_document(
    db: Session,
    title: str,
    filename: str,
    file_bytes: bytes,
    ext: str,
    user: User,
    factory_id: int | None = None,
    machine_type: str | None = None,
    document_version: str = "1.0",
    source: str = "manual_upload",
) -> KnowledgeDocument:
    if user.role == UserRole.VIEWER.value:
        raise AppError("Viewers cannot upload knowledge documents.", status.HTTP_403_FORBIDDEN)

    if factory_id is not None:
        get_factory_or_404(db, factory_id, user)

    kb_dir = settings.DATA_DIR / "uploads" / "knowledge"
    kb_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(UTC).strftime("%Y%m%d%H%M%S")
    stored_path = kb_dir / f"{ts}_{Path(filename).name}"
    stored_path.write_bytes(file_bytes)

    doc = KnowledgeDocument(
        factory_id=factory_id,
        uploaded_by_id=user.id,
        title=title.strip(),
        filename=filename,
        file_type=ext.lstrip("."),
        file_path=str(stored_path),
        machine_type=machine_type.strip() if machine_type else None,
        document_version=document_version,
        source=source,
        indexing_status="pending",
    )
    db.add(doc)
    db.flush()

    try:
        pages = extract_text_from_file(stored_path, doc.file_type)
        chunks = chunk_extracted_pages(
            pages=pages,
            document_id=doc.id,
            document_name=doc.title,
            factory_id=doc.factory_id,
            machine_type=doc.machine_type,
            source=doc.source,
            document_version=doc.document_version,
        )
        if not chunks:
            raise AppError("Document produced zero indexable chunks.", 400, "empty_chunks")

        vectors = embedding_provider.embed_documents([c.content for c in chunks])
        qdrant_store.upsert_chunks(chunks, vectors)
        bm25_store.add_chunks(chunks)

        doc.chunk_count = len(chunks)
        doc.indexing_status = "indexed"
        doc.metadata_json = {"pages_extracted": len(pages)}
    except Exception as exc:
        doc.indexing_status = "failed"
        doc.error_message = str(exc)
        db.commit()
        raise

    record_audit_log(
        db,
        action="knowledge.upload",
        resource_type="knowledge_document",
        resource_id=doc.id,
        user_id=user.id,
        factory_id=doc.factory_id,
        details={"title": doc.title, "chunks": doc.chunk_count},
    )
    db.commit()
    db.refresh(doc)
    return doc


def list_knowledge_documents(
    db: Session,
    user: User,
    factory_id: int | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    stmt = select(KnowledgeDocument).order_by(KnowledgeDocument.created_at.desc())
    if user.role != UserRole.ADMIN.value:
        allowed_ids = [
            f.id
            for f in db.execute(select(Factory)).scalars().all()
            if user_can_access_factory(user, f)
        ]
        stmt = stmt.where(
            (KnowledgeDocument.factory_id.is_(None))
            | (KnowledgeDocument.factory_id.in_(allowed_ids))
        )
    if factory_id is not None:
        stmt = stmt.where(KnowledgeDocument.factory_id == factory_id)
    return paginate_query(db, stmt, page=page, page_size=page_size)


def delete_knowledge_document(db: Session, document_id: int, user: User) -> None:
    if user.role == UserRole.VIEWER.value:
        raise AppError("Viewers cannot delete knowledge documents.", status.HTTP_403_FORBIDDEN)

    doc = db.execute(
        select(KnowledgeDocument).where(KnowledgeDocument.id == document_id)
    ).scalar_one_or_none()
    if not doc:
        raise AppError("Knowledge document not found.", status.HTTP_404_NOT_FOUND)
    if doc.factory_id is not None:
        get_factory_or_404(db, doc.factory_id, user)

    qdrant_store.delete_document(doc.id)
    bm25_store.delete_document(doc.id)

    record_audit_log(
        db,
        action="knowledge.delete",
        resource_type="knowledge_document",
        resource_id=doc.id,
        user_id=user.id,
        factory_id=doc.factory_id,
        details={"title": doc.title},
    )
    db.delete(doc)
    db.commit()


def get_allowed_factory_ids_for_user(db: Session, user: User) -> list[int] | None:
    if user.role == UserRole.ADMIN.value:
        return None
    factories = db.execute(select(Factory)).scalars().all()
    return [f.id for f in factories if user_can_access_factory(user, f)]
