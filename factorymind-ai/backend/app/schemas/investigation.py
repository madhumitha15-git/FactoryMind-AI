from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class InvestigationCreateRequest(BaseModel):
    machine_id: int
    trigger_reason: str = Field(..., min_length=3, max_length=255)
    user_notes: str | None = None


class MaintenancePlanResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    investigation_id: int
    machine_id: int
    factory_id: int
    risk_level: str
    urgency: str
    confidence: float
    summary: str
    inspection_steps: list[str]
    maintenance_actions: list[str]
    required_tools_parts: list[str]
    citations: list[dict[str, Any]]
    status: str
    technician_comments: str | None = None
    created_at: datetime
    updated_at: datetime | None = None


class ApprovalRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    investigation_id: int
    maintenance_plan_id: int
    requested_by_id: int | None = None
    reviewed_by_id: int | None = None
    status: str
    reviewer_comments: str | None = None
    modifications: dict[str, Any] | None = None
    requested_at: datetime
    reviewed_at: datetime | None = None


class InvestigationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    machine_id: int
    factory_id: int
    initiated_by_id: int | None = None
    trigger_reason: str
    user_notes: str | None = None
    status: str
    risk_level: str
    observed_facts: list[str] | None = None
    model_predictions: dict[str, Any] | None = None
    possible_causes: list[str] | None = None
    confirmed_causes: list[str] | None = None
    supporting_evidence: list[dict[str, Any]] | None = None
    citations: list[dict[str, Any]] | None = None
    evidence_sufficient: bool
    limitations: str | None = None
    summary: str | None = None
    graph_thread_id: str
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime | None = None
    completed_at: datetime | None = None
    maintenance_plan: MaintenancePlanResponse | None = None
    approval_request: ApprovalRequestResponse | None = None


class ApprovalDecisionRequest(BaseModel):
    comments: str | None = None
    modified_inspection_steps: list[str] | None = None
    modified_maintenance_actions: list[str] | None = None
    modified_urgency: str | None = None
