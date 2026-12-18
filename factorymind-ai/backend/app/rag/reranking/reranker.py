import math
from typing import Any

from app.rag.retrieval.bm25_store import tokenize
from app.rag.retrieval.embeddings import SentenceTransformerEmbedder, embedding_provider


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(x * x for x in b)) or 1.0
    return dot / (na * nb)


class HybridReranker:
    """Reranks RRF candidates using semantic similarity, exact lexical overlap, and RRF prior."""

    def __init__(self, embedder: SentenceTransformerEmbedder = embedding_provider) -> None:
        self.embedder = embedder

    def rerank(self, query: str, candidates: list[dict[str, Any]], top_k: int = 5) -> list[dict[str, Any]]:
        if not candidates:
            return []

        q_tokens = set(tokenize(query))
        q_vec = self.embedder.embed_query(query)
        doc_vecs = self.embedder.embed_documents([c["content"] for c in candidates])

        max_rrf = max((float(c.get("rrf_score", 0.0)) for c in candidates), default=1.0) or 1.0

        reranked: list[dict[str, Any]] = []
        for cand, d_vec in zip(candidates, doc_vecs, strict=False):
            c_tokens = set(tokenize(cand["content"] + " " + str(cand.get("document_name", ""))))
            lexical_overlap = (
                len(q_tokens & c_tokens) / max(1, len(q_tokens))
                if q_tokens
                else 0.0
            )
            semantic_sim = max(0.0, _cosine(q_vec, d_vec))
            rrf_norm = float(cand.get("rrf_score", 0.0)) / max_rrf

            rerank_score = 0.50 * semantic_sim + 0.30 * lexical_overlap + 0.20 * rrf_norm
            enriched = dict(cand)
            enriched["rerank_score"] = round(float(rerank_score), 5)
            enriched["score"] = enriched["rerank_score"]
            reranked.append(enriched)

        reranked.sort(key=lambda item: item["rerank_score"], reverse=True)
        return reranked[:top_k]


reranker = HybridReranker()
