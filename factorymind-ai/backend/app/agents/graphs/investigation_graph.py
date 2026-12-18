from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import RetryPolicy

from app.agents.nodes.analysis_nodes import anomaly_analysis_node, ml_risk_analysis_node
from app.agents.nodes.intake_context import (
    investigation_intake_node,
    machine_context_retrieval_node,
)
from app.agents.nodes.investigation_nodes import (
    evidence_validation_node,
    knowledge_retrieval_node,
    root_cause_investigation_node,
)
from app.agents.nodes.plan_approval_nodes import (
    human_approval_node,
    investigation_finalization_node,
    maintenance_plan_generation_node,
)
from app.agents.state.investigation_state import InvestigationState


def _route_after_context(state: InvestigationState) -> str:
    if state.get("status") == "failed":
        return END
    return "ml_risk_analysis"


def _route_after_evidence(state: InvestigationState) -> str:
    """Conditional edge: retry knowledge retrieval once with broader terms if no docs matched."""
    rag_results = state.get("rag_results") or []
    retry_count = int(state.get("retry_count") or 0)
    if not rag_results and retry_count < 2:
        return "knowledge_retrieval"
    return "maintenance_plan_generation"


def build_investigation_graph(checkpointer: MemorySaver | None = None):
    """Build the 10-node LangGraph investigation workflow with HITL interruption and checkpointing."""
    graph = StateGraph(InvestigationState)

    retry_policy = RetryPolicy(max_attempts=2)

    graph.add_node("investigation_intake", investigation_intake_node)
    graph.add_node("machine_context_retrieval", machine_context_retrieval_node)
    graph.add_node("ml_risk_analysis", ml_risk_analysis_node, retry=retry_policy)
    graph.add_node("anomaly_analysis", anomaly_analysis_node, retry=retry_policy)
    graph.add_node("knowledge_retrieval", knowledge_retrieval_node, retry=retry_policy)
    graph.add_node("root_cause_investigation", root_cause_investigation_node, retry=retry_policy)
    graph.add_node("evidence_validation", evidence_validation_node)
    graph.add_node("maintenance_plan_generation", maintenance_plan_generation_node)
    graph.add_node("human_approval", human_approval_node)
    graph.add_node("investigation_finalization", investigation_finalization_node)

    graph.add_edge(START, "investigation_intake")
    graph.add_edge("investigation_intake", "machine_context_retrieval")
    graph.add_conditional_edges(
        "machine_context_retrieval",
        _route_after_context,
        {"ml_risk_analysis": "ml_risk_analysis", END: END},
    )
    graph.add_edge("ml_risk_analysis", "anomaly_analysis")
    graph.add_edge("anomaly_analysis", "knowledge_retrieval")
    graph.add_edge("knowledge_retrieval", "root_cause_investigation")
    graph.add_edge("root_cause_investigation", "evidence_validation")
    graph.add_conditional_edges(
        "evidence_validation",
        _route_after_evidence,
        {
            "knowledge_retrieval": "knowledge_retrieval",
            "maintenance_plan_generation": "maintenance_plan_generation",
        },
    )
    graph.add_edge("maintenance_plan_generation", "human_approval")
    graph.add_edge("human_approval", "investigation_finalization")
    graph.add_edge("investigation_finalization", END)

    cp = checkpointer or MemorySaver()
    return graph.compile(checkpointer=cp, interrupt_before=["human_approval"])


_checkpointer = MemorySaver()
investigation_graph = build_investigation_graph(_checkpointer)
