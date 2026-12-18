from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class MachineCreate(BaseModel):
    machine_code: str = Field(..., min_length=2, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    name: str = Field(..., min_length=2, max_length=150)
    factory_id: int
    machine_type: str = Field(..., min_length=1, max_length=64)
    description: str | None = None
    installation_date: date | None = None
    status: Literal["operational", "warning", "critical", "under_maintenance", "offline"] = "operational"
    metadata_json: dict[str, Any] | None = None


class MachineUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    machine_type: str | None = Field(default=None, min_length=1, max_length=64)
    description: str | None = None
    installation_date: date | None = None
    status: Literal["operational", "warning", "critical", "under_maintenance", "offline"] | None = None
    metadata_json: dict[str, Any] | None = None


class MachineResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    machine_code: str
    name: str
    factory_id: int
    machine_type: str
    description: str | None = None
    status: str
    installation_date: date | None = None
    health_score: float
    risk_level: str
    latest_failure_probability: float | None = None
    latest_anomaly_score: float | None = None
    metadata_json: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime | None = None


class SensorReadingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    machine_id: int
    dataset_import_id: int | None = None
    udi: int | None = None
    product_id: str | None = None
    product_type: str | None = None
    air_temperature_k: float
    process_temperature_k: float
    rotational_speed_rpm: float
    torque_nm: float
    tool_wear_min: float
    machine_failure: bool | None = None
    twf: bool | None = None
    hdf: bool | None = None
    pwf: bool | None = None
    osf: bool | None = None
    rnf: bool | None = None
    is_simulated: bool
    source: str
    simulated_timestamp: datetime | None = None
    extra_metadata: dict[str, Any] | None = None
    ingested_at: datetime


class MachineHealthResponse(BaseModel):
    machine_id: int
    machine_code: str
    machine_name: str
    status: str
    health_score: float
    risk_level: str
    failure_probability: float | None = None
    anomaly_score: float | None = None
    is_anomaly_detected: bool = False
    confirmed_failure_in_latest_reading: bool | None = None
    supporting_evidence: list[str] = Field(default_factory=list)
    recommended_next_action: str
    thresholds_applied: dict[str, Any] = Field(default_factory=dict)
    latest_reading: SensorReadingResponse | None = None
    top_shap_features: list[dict[str, Any]] = Field(default_factory=list)


class MachineHistoryResponse(BaseModel):
    machine: MachineResponse
    sensor_readings: list[SensorReadingResponse]
    recent_predictions: list[dict[str, Any]]
    recent_anomalies: list[dict[str, Any]]
    maintenance_records: list[dict[str, Any]]
    investigations: list[dict[str, Any]]
