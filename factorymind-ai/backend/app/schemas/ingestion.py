from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class DatasetImportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    factory_id: int
    machine_id: int | None = None
    uploaded_by_id: int | None = None
    filename: str
    file_hash: str | None = None
    source_type: str
    status: str
    total_rows: int
    imported_rows: int
    duplicate_rows: int
    invalid_rows: int
    error_summary: dict[str, Any] | None = None
    provenance_metadata: dict[str, Any] | None = None
    created_at: datetime
    completed_at: datetime | None = None


class IngestionSummaryResponse(BaseModel):
    job: DatasetImportResponse
    message: str
    sample_errors: list[dict[str, Any]] = Field(default_factory=list)


class RestSensorPayload(BaseModel):
    """Modular REST sensor ingestion schema for future live/edge extensions."""

    machine_id: int
    product_id: str | None = None
    product_type: str = Field(default="M", pattern=r"^[LMH]$")
    air_temperature_k: float = Field(..., ge=200.0, le=400.0)
    process_temperature_k: float = Field(..., ge=200.0, le=450.0)
    rotational_speed_rpm: float = Field(..., ge=0.0, le=10000.0)
    torque_nm: float = Field(..., ge=0.0, le=500.0)
    tool_wear_min: float = Field(..., ge=0.0, le=1000.0)
    is_simulated: bool = False
    source: str = "rest_api"
    extra_metadata: dict[str, Any] | None = None
