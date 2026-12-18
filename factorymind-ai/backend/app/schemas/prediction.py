from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class SensorInputFeatures(BaseModel):
    product_type: str = Field(default="M", pattern=r"^[LMH]$")
    air_temperature_k: float = Field(..., ge=200.0, le=400.0)
    process_temperature_k: float = Field(..., ge=200.0, le=450.0)
    rotational_speed_rpm: float = Field(..., ge=0.0, le=10000.0)
    torque_nm: float = Field(..., ge=0.0, le=500.0)
    tool_wear_min: float = Field(..., ge=0.0, le=1000.0)


class FailurePredictionRequest(BaseModel):
    machine_id: int
    sensor_reading_id: int | None = None
    features: SensorInputFeatures | None = None
    is_simulated: bool = False


class FailurePredictionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    machine_id: int
    sensor_reading_id: int | None = None
    model_version_id: int | None = None
    failure_probability: float
    predicted_failure: bool
    risk_level: str
    health_score: float
    shap_values: dict[str, float] | None = None
    top_features: list[dict[str, Any]] | None = None
    explanation_summary: str | None = None
    is_simulated: bool
    created_at: datetime


class AnomalyDetectionRequest(BaseModel):
    machine_id: int
    sensor_reading_id: int | None = None
    features: SensorInputFeatures | None = None
    is_simulated: bool = False


class AnomalyEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    machine_id: int
    sensor_reading_id: int | None = None
    model_version_id: int | None = None
    anomaly_score: float
    is_anomaly: bool
    severity: str
    unusual_sensors: list[dict[str, Any]] | None = None
    explanation: str | None = None
    is_simulated: bool
    acknowledged: bool
    detected_at: datetime


class MLModelVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    model_name: str
    model_type: str
    version: str
    algorithm: str
    artifact_path: str
    feature_columns: list[str]
    metrics: dict[str, Any]
    training_dataset_info: dict[str, Any] | None = None
    is_active: bool
    trained_at: datetime


class DashboardOverviewResponse(BaseModel):
    total_factories: int
    total_machines: int
    operational_machines: int
    warning_machines: int
    critical_machines: int
    under_maintenance_machines: int
    offline_machines: int
    total_predictions: int
    high_risk_predictions: int
    anomalies_detected: int
    pending_approvals: int
    risk_distribution: list[dict[str, Any]]
    failure_prediction_distribution: list[dict[str, Any]]
    factory_health_overview: list[dict[str, Any]]
    sensor_trends: list[dict[str, Any]]
    anomaly_timeline: list[dict[str, Any]]
