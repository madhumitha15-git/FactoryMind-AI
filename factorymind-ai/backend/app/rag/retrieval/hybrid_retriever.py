from typing import Any

from app.rag.retrieval.bm25_store import BM25IndexStore, bm25_store
from app.rag.retrieval.embeddings import SentenceTransformerEmbedder, embedding_provider
from app.rag.retrieval.qdrant_store import QdrantVectorStore, qdrant_store


def reciprocal_rank_fusion(
    dense_hits: list[dict[str, Any]],
    sparse_hits: list[dict[str, Any]],
    k: int = 60,
) -> list[dict[str, Any]]:
    """Fuse dense (Qdrant) and sparse (BM25) rankings via Reciprocal Rank Fusion (RRF)."""
    fused: dict[str, dict[str, Any]] = {}

    for rank, item in enumerate(dense_hits, start=1):
        cid = item["chunk_id"]
        entry = fused.setdefault(cid, dict(item))
        entry["dense_score"] = item.get("dense_score", 0.0)
        entry["rrf_score"] = entry.get("rrf_score", 0.0) + (1.0 / (k + rank))

    for rank, item in enumerate(sparse_hits, start=1):
        cid = item["chunk_id"]
        entry = fused.setdefault(cid, dict(item))
        entry["sparse_score"] = item.get("sparse_score", 0.0)
        entry["rrf_score"] = entry.get("rrf_score", 0.0) + (1.0 / (k + rank))

    ranked = sorted(fused.values(), key=lambda x: x.get("rrf_score", 0.0), reverse=True)
    for item in ranked:
        item["score"] = round(float(item.get("rrf_score", 0.0)), 6)
    return ranked


class HybridRetriever:
    """Combines Qdrant dense vector retrieval with BM25 sparse retrieval using RRF."""

    def __init__(
        self,
        vector_store: QdrantVectorStore = qdrant_store,
        lexical_store: BM25IndexStore = bm25_store,
        embedder: SentenceTransformerEmbedder = embedding_provider,
    ) -> None:
        self.vector_store = vector_store
        self.lexical_store = lexical_store
        self.embedder = embedder

    def retrieve(
        self,
        query: str,
        top_k: int = 10,
        factory_id: int | None = None,
        machine_type: str | None = None,
        allowed_factory_ids: list[int] | None = None,
    ) -> list[dict[str, Any]]:
        query_vec = self.embedder.embed_query(query)
        dense_hits = self.vector_store.search(
            query_vector=query_vec,
            top_k=max(top_k * 2, 12),
            factory_id=factory_id,
            machine_type=machine_type,
            allowed_factory_ids=allowed_factory_ids,
        )
        sparse_hits = self.lexical_store.search(
            query=query,
            top_k=max(top_k * 2, 12),
            factory_id=factory_id,
            machine_type=machine_type,
            allowed_factory_ids=allowed_factory_ids,
        )
        fused = reciprocal_rank_fusion(dense_hits, sparse_hits, k=60)
        return fused[: max(top_k * 2, 10)]


hybrid_retriever = HybridRetriever()
