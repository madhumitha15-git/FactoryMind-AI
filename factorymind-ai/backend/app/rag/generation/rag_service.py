from typing import Any

from app.core.config import settings
from app.core.logging import logger
from app.rag.reranking.reranker import HybridReranker
from app.rag.reranking.reranker import reranker as default_reranker
from app.rag.retrieval.hybrid_retriever import HybridRetriever
from app.rag.retrieval.hybrid_retriever import hybrid_retriever as default_retriever


def build_citations(chunks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    citations: list[dict[str, Any]] = []
    for c in chunks:
        citations.append(
            {
                "document_id": c["document_id"],
                "document_name": c["document_name"],
                "document_version": c.get("document_version", "1.0"),
                "page_number": c.get("page_number"),
                "chunk_id": c["chunk_id"],
                "source": c.get("source", "manual_upload"),
                "score": c.get("rerank_score") or c.get("score", 0.0),
                "excerpt": c["content"][:220],
            }
        )
    return citations


class RAGService:
    """Grounded Hybrid RAG query & citation synthesis service."""

    def __init__(
        self,
        retriever: HybridRetriever = default_retriever,
        reranker_svc: HybridReranker = default_reranker,
    ) -> None:
        self.retriever = retriever
        self.reranker = reranker_svc

    def query(
        self,
        query: str,
        top_k: int = 5,
        factory_id: int | None = None,
        machine_type: str | None = None,
        allowed_factory_ids: list[int] | None = None,
        generate_answer: bool = True,
    ) -> dict[str, Any]:
        candidates = self.retriever.retrieve(
            query=query,
            top_k=max(top_k * 2, 10),
            factory_id=factory_id,
            machine_type=machine_type,
            allowed_factory_ids=allowed_factory_ids,
        )
        ranked = self.reranker.rerank(query=query, candidates=candidates, top_k=top_k)

        # Filter weak noise if score is extremely low
        strong_hits = [r for r in ranked if r.get("rerank_score", 0.0) >= 0.12]
        evidence_sufficient = len(strong_hits) > 0
        citations = build_citations(strong_hits if strong_hits else ranked[:2])

        answer: str | None = None
        if generate_answer:
            if not evidence_sufficient:
                answer = (
                    "Insufficient evidence in the indexed technical manuals and SOPs to answer "
                    "this query reliably. Please upload relevant maintenance documentation."
                )
            else:
                answer = self._synthesize_grounded_answer(query, strong_hits)

        return {
            "query": query,
            "answer": answer,
            "evidence_sufficient": evidence_sufficient,
            "citations": citations if evidence_sufficient else [],
            "results": ranked,
        }

    def _synthesize_grounded_answer(self, query: str, chunks: list[dict[str, Any]]) -> str:
        context_blocks = []
        for idx, c in enumerate(chunks, start=1):
            page_str = f"Page {c['page_number']}" if c.get("page_number") else "Page N/A"
            context_blocks.append(
                f"[{idx}] Source: {c['document_name']} (v{c.get('document_version', '1.0')}, "
                f"{page_str}, Chunk {c['chunk_id']})\n{c['content']}"
            )
        context_text = "\n\n".join(context_blocks)

        if settings.GROQ_API_KEY:
            try:
                from langchain_core.messages import HumanMessage, SystemMessage
                from langchain_groq import ChatGroq

                llm = ChatGroq(
                    api_key=settings.GROQ_API_KEY,
                    model=settings.GROQ_MODEL,
                    temperature=0.1,
                )
                sys_prompt = (
                    "You are FactoryMind AI's Industrial Maintenance Knowledge Assistant. "
                    "Answer the user question ONLY using the provided retrieved technical documentation. "
                    "Always cite sources inline using [1], [2], etc. with document name and page number where available. "
                    "If the retrieved excerpts do not fully answer the question, explicitly state what is missing. "
                    "Never invent specifications, sensor limits, or part numbers."
                )
                resp = llm.invoke(
                    [
                        SystemMessage(content=sys_prompt),
                        HumanMessage(content=f"Question: {query}\n\nRetrieved Evidence:\n{context_text}"),
                    ]
                )
                return str(resp.content)
            except Exception as exc:
                logger.warning("Groq LLM call failed during RAG synthesis: %s", exc)

        # Transparent deterministic evidence summary when GROQ_API_KEY is not set
        bullet_lines = [
            f"- **[{idx}] {c['document_name']}** "
            f"({'Page ' + str(c['page_number']) if c.get('page_number') else 'Section'}): "
            f"{c['content'][:320].strip()}"
            for idx, c in enumerate(chunks[:3], start=1)
        ]
        return (
            "Retrieved grounded evidence from indexed industrial documentation "
            "(configure `GROQ_API_KEY` for Llama natural-language synthesis):\n\n"
            + "\n".join(bullet_lines)
        )


rag_service = RAGService()
