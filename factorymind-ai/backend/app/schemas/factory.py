from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class FactoryCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    code: str = Field(..., min_length=2, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    location: str | None = Field(default=None, max_length=200)
    industry_type: str = Field(default="Discrete Manufacturing", max_length=100)
    description: str | None = None
    is_shared: bool = False
    metadata_json: dict[str, Any] | None = None


class FactoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    location: str | None = Field(default=None, max_length=200)
    industry_type: str | None = Field(default=None, max_length=100)
    description: str | None = None
    is_shared: bool | None = None
    metadata_json: dict[str, Any] | None = None


class FactoryStatsResponse(BaseModel):
    total_machines: int = 0
    operational_machines: int = 0
    warning_machines: int = 0
    critical_machines: int = 0
    under_maintenance_machines: int = 0
    offline_machines: int = 0
    avg_health_score: float = 100.0
    active_anomalies: int = 0
    pending_approvals: int = 0


class FactoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    code: str
    location: str | None = None
    industry_type: str
    description: str | None = None
    owner_id: int
    is_shared: bool
    metadata_json: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime | None = None
    stats: FactoryStatsResponse | None = None
