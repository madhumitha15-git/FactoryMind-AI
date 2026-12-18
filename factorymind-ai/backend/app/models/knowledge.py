from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base
from app.models.types import JSONBVariant


class KnowledgeDocument(Base):
    """Indexed technical manual, SOP, or troubleshooting guide in Hybrid RAG."""

    __tablename__ = "knowledge_documents"
    __table_args__ = (
        CheckConstraint(
            "indexing_status IN ('pending', 'indexed', 'failed')",
            name="ck_knowledge_documents_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    factory_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("factories.id", ondelete="CASCADE"), nullable=True, index=True
    )
    uploaded_by_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_type: Mapped[str] = mapped_column(String(32), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    machine_type: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    document_version: Mapped[str] = mapped_column(String(32), nullable=False, default="1.0")
    source: Mapped[str] = mapped_column(String(120), nullable=False, default="manual_upload")
    chunk_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    indexing_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending", index=True
    )
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSONBVariant, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, server_default=func.now(), onupdate=func.now()
    )
