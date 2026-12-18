from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class MaintenanceRecordCreate(BaseModel):
    machine_id: int
    plan_id: int | None = None
    maintenance_type: Literal["preventive", "corrective", "inspection", "emergency"] = "corrective"
    title: str = Field(..., min_length=3, max_length=200)
    description: str = Field(..., min_length=3)
    actions_taken: str | None = None
    parts_replaced: list[str] | None = None
    outcome: str = Field(default="completed", max_length=64)
    downtime_hours: float | None = Field(default=None, ge=0.0)
    cost: float | None = Field(default=None, ge=0.0)


class MaintenanceRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    machine_id: int
    factory_id: int
    plan_id: int | None = None
    performed_by_id: int | None = None
    maintenance_type: str
    title: str
    description: str
    actions_taken: str | None = None
    parts_replaced: list[str] | None = None
    outcome: str
    downtime_hours: float | None = None
    cost: float | None = None
    performed_at: datetime
    created_at: datetime
