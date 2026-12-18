from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.models.types import JSONBVariant

if TYPE_CHECKING:
    from app.models.machine import Machine


class MLModelVersion(Base):
    """Persisted ML model metadata, training provenance, and evaluation metrics."""

    __tablename__ = "ml_model_versions"
    __table_args__ = (
        CheckConstraint(
            "model_type IN ('failure_prediction', 'anomaly_detection')",
            name="ck_ml_model_versions_type",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    model_name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    model_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    version: Mapped[str] = mapped_column(String(64), nullable=False)
    algorithm: Mapped[str] = mapped_column(String(64), nullable=False)
    artifact_path: Mapped[str] = mapped_column(String(500), nullable=False)
    feature_columns: Mapped[list[str]] = mapped_column(JSONBVariant, nullable=False)
    metrics: Mapped[dict[str, Any]] = mapped_column(JSONBVariant, nullable=False)
    training_dataset_info: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBVariant, nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    trained_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class PredictionResult(Base):
    """Failure probability prediction + SHAP explainability output for a machine."""

    __tablename__ = "prediction_results"
    __table_args__ = (
        CheckConstraint(
            "risk_level IN ('low', 'medium', 'high', 'critical')",
            name="ck_prediction_results_risk_level",
        ),
        Index("ix_prediction_results_machine_created", "machine_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    machine_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("machines.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sensor_reading_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("sensor_readings.id", ondelete="SET NULL"), nullable=True, index=True
    )
    model_version_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("ml_model_versions.id", ondelete="SET NULL"), nullable=True
    )
    failure_probability: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_failure: Mapped[bool] = mapped_column(Boolean, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    health_score: Mapped[float] = mapped_column(Float, nullable=False)
    shap_values: Mapped[dict[str, float] | None] = mapped_column(JSONBVariant, nullable=True)
    top_features: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONBVariant, nullable=True)
    explanation_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), index=True
    )

    machine: Mapped["Machine"] = relationship(back_populates="predictions")


class AnomalyEvent(Base):
    """Isolation Forest anomaly detection event (distinct from confirmed failure)."""

    __tablename__ = "anomaly_events"
    __table_args__ = (
        CheckConstraint(
            "severity IN ('low', 'medium', 'high', 'critical')",
            name="ck_anomaly_events_severity",
        ),
        Index("ix_anomaly_events_machine_detected", "machine_id", "detected_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    machine_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("machines.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sensor_reading_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("sensor_readings.id", ondelete="SET NULL"), nullable=True, index=True
    )
    model_version_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("ml_model_versions.id", ondelete="SET NULL"), nullable=True
    )
    anomaly_score: Mapped[float] = mapped_column(Float, nullable=False)
    is_anomaly: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    severity: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    unusual_sensors: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONBVariant, nullable=True
    )
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    acknowledged: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), index=True
    )

    machine: Mapped["Machine"] = relationship(back_populates="anomalies")
