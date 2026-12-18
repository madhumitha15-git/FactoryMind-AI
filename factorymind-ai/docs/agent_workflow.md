# FactoryMind AI — LangGraph Agentic Investigation Workflow

## 10-Node StateGraph Workflow with Human-in-the-Loop (HITL)

```mermaid
stateDiagram-v2
    [*] --> investigation_intake
    investigation_intake --> machine_context_retrieval
    machine_context_retrieval --> ml_risk_analysis : Machine Found
    machine_context_retrieval --> [*] : Failed / Not Found
    ml_risk_analysis --> anomaly_analysis
    anomaly_analysis --> knowledge_retrieval
    knowledge_retrieval --> root_cause_investigation
    root_cause_investigation --> evidence_validation
    evidence_validation --> knowledge_retrieval : Empty Docs & Retry < 2
    evidence_validation --> maintenance_plan_generation : Ready
    maintenance_plan_generation --> human_approval : Pause (interrupt_before)
    human_approval --> investigation_finalization : Engineer Approve / Reject / Modify
    investigation_finalization --> [*]
```

## Workflow Guarantees
1. **Typed State (`InvestigationState`)**: Preserves telemetry, ML outputs, RAG citations, evidence sufficiency, and reviewer decisions.
2. **Checkpointing & Persistence**: LangGraph `MemorySaver` checkpoints paused threads while PostgreSQL persists `InvestigationReport`, `MaintenancePlan`, `ApprovalRequest`, and `AuditLog`.
3. **Human-in-the-Loop Safety**: The workflow halts at `awaiting_approval` before `human_approval`. No autonomous physical or destructive action is ever executed.
4. **Fact vs Prediction Separation**: Observed telemetry facts, ML risk probabilities, possible root causes, and confirmed failure flags are explicitly separated.
