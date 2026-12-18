from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base
from app.models.types import JSONBVariant


class InvestigationReport(Base):
    """Persisted LangGraph root-cause investigation report and workflow state."""

    __tablename__ = "investigation_reports"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'running', 'awaiting_approval', 'approved', 'rejected', 'completed', 'failed')",
            name="ck_investigation_reports_status",
        ),
        CheckConstraint(
            "risk_level IN ('low', 'medium', 'high', 'critical')",
            name="ck_investigation_reports_risk_level",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    machine_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("machines.id", ondelete="CASCADE"), nullable=False, index=True
    )
    factory_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("factories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    initiated_by_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    trigger_reason: Mapped[str] = mapped_column(String(255), nullable=False)
    user_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending", index=True)
    risk_level: Mapped[str] = mapped_column(String(32), nullable=False, default="medium", index=True)

    observed_facts: Mapped[list[str] | None] = mapped_column(JSONBVariant, nullable=True)
    model_predictions: Mapped[dict[str, Any] | None] = mapped_column(JSONBVariant, nullable=True)
    possible_causes: Mapped[list[str] | None] = mapped_column(JSONBVariant, nullable=True)
    confirmed_causes: Mapped[list[str] | None] = mapped_column(JSONBVariant, nullable=True)
    supporting_evidence: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONBVariant, nullable=True
    )
    citations: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONBVariant, nullable=True)
    evidence_sufficient: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    limitations: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)

    graph_thread_id: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    state_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSONBVariant, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), index=True
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, server_default=func.now(), onupdate=func.now()
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ApprovalRequest(Base):
    """Human-in-the-loop (HITL) approval decision record for a maintenance plan."""

    __tablename__ = "approval_requests"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected', 'modified')",
            name="ck_approval_requests_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    investigation_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("investigation_reports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    maintenance_plan_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("maintenance_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    requested_by_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_by_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending", index=True)
    reviewer_comments: Mapped[str | None] = mapped_column(Text, nullable=True)
    modifications: Mapped[dict[str, Any] | None] = mapped_column(JSONBVariant, nullable=True)
    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
