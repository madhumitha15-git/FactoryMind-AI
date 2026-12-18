from datetime import date, datetime
from typing import TYPE_CHECKING, Any, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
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
    from app.models.dataset import DatasetImport
    from app.models.factory import Factory
    from app.models.prediction import AnomalyEvent, PredictionResult


class Machine(Base):
    """Monitored industrial machine belonging to a factory."""

    __tablename__ = "machines"
    __table_args__ = (
        CheckConstraint(
            "status IN ('operational', 'warning', 'critical', 'under_maintenance', 'offline')",
            name="ck_machines_status",
        ),
        CheckConstraint(
            "risk_level IN ('low', 'medium', 'high', 'critical')",
            name="ck_machines_risk_level",
        ),
        CheckConstraint(
            "health_score >= 0.0 AND health_score <= 100.0",
            name="ck_machines_health_score_range",
        ),
        Index("ix_machines_factory_status", "factory_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    machine_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    factory_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("factories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    machine_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="operational", index=True)
    installation_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    health_score: Mapped[float] = mapped_column(Float, nullable=False, default=100.0)
    risk_level: Mapped[str] = mapped_column(String(32), nullable=False, default="low", index=True)
    latest_failure_probability: Mapped[float | None] = mapped_column(Float, nullable=True)
    latest_anomaly_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSONBVariant, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, server_default=func.now(), onupdate=func.now()
    )

    factory: Mapped["Factory"] = relationship(back_populates="machines")
    sensor_readings: Mapped[list["SensorReading"]] = relationship(
        back_populates="machine", cascade="all, delete-orphan"
    )
    predictions: Mapped[list["PredictionResult"]] = relationship(
        back_populates="machine", cascade="all, delete-orphan"
    )
    anomalies: Mapped[list["AnomalyEvent"]] = relationship(
        back_populates="machine", cascade="all, delete-orphan"
    )


class SensorReading(Base):
    """Sensor reading row from CSV ingestion or explicitly labeled simulation."""

    __tablename__ = "sensor_readings"
    __table_args__ = (
        Index("ix_sensor_readings_machine_ingested", "machine_id", "ingested_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    machine_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("machines.id", ondelete="CASCADE"), nullable=False, index=True
    )
    dataset_import_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("dataset_imports.id", ondelete="SET NULL"), nullable=True, index=True
    )
    udi: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    product_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    product_type: Mapped[str | None] = mapped_column(String(16), nullable=True)
    air_temperature_k: Mapped[float] = mapped_column(Float, nullable=False)
    process_temperature_k: Mapped[float] = mapped_column(Float, nullable=False)
    rotational_speed_rpm: Mapped[float] = mapped_column(Float, nullable=False)
    torque_nm: Mapped[float] = mapped_column(Float, nullable=False)
    tool_wear_min: Mapped[float] = mapped_column(Float, nullable=False)

    # Actual ground-truth failure labels from historical dataset (NULL if unknown)
    machine_failure: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    twf: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    hdf: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    pwf: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    osf: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    rnf: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    # Provenance: original AI4I dataset does NOT have real event timestamps (NULL).
    # Simulated telemetry explicitly sets is_simulated=True and simulated_timestamp.
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="csv")
    simulated_timestamp: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    extra_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSONBVariant, nullable=True)
    ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), index=True
    )

    machine: Mapped["Machine"] = relationship(back_populates="sensor_readings")
    dataset_import: Mapped[Optional["DatasetImport"]] = relationship(back_populates="sensor_readings")
