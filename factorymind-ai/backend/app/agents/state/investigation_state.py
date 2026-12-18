from typing import Any, TypedDict


class InvestigationState(TypedDict, total=False):
    investigation_id: int
    thread_id: str
    machine_id: int
    factory_id: int
    user_id: int
    trigger_reason: str
    user_notes: str | None
    status: str
    risk_level: str

    # Context & Telemetry
    machine_context: dict[str, Any]
    latest_reading: dict[str, Any] | None
    previous_anomalies: list[dict[str, Any]]
    previous_predictions: list[dict[str, Any]]
    maintenance_history: list[dict[str, Any]]

    # ML & Anomaly outputs
    ml_output: dict[str, Any]
    anomaly_output: dict[str, Any]

    # RAG & Root Cause
    rag_results: list[dict[str, Any]]
    citations: list[dict[str, Any]]
    observed_facts: list[str]
    model_predictions: dict[str, Any]
    possible_causes: list[str]
    confirmed_causes: list[str]
    supporting_evidence: list[dict[str, Any]]
    evidence_sufficient: bool
    limitations: str | None

    # Maintenance Plan & HITL Approval
    plan_output: dict[str, Any]
    approval_decision: str | None  # approved | rejected | modified
    reviewer_comments: str | None
    modifications: dict[str, Any] | None
    reviewed_by_id: int | None

    summary: str
    node_history: list[str]
    retry_count: int
    error_message: str | None
