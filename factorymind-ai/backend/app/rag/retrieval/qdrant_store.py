import uuid
from typing import Any

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PointStruct,
    VectorParams,
)

from app.core.config import settings
from app.core.logging import logger
from app.rag.ingestion.chunker import DocumentChunk


class QdrantVectorStore:
    """Qdrant dense vector store supporting metadata filtering and document deletion."""

    def __init__(
        self,
        url: str = settings.QDRANT_URL,
        api_key: str = settings.QDRANT_API_KEY,
        collection_name: str = settings.QDRANT_COLLECTION,
        vector_size: int = 384,
    ) -> None:
        self.url = url
        self.api_key = api_key or None
        self.collection_name = collection_name
        self.vector_size = vector_size
        self._client: QdrantClient | None = None

    def set_client(self, client: QdrantClient) -> None:
        """Allow dependency injection (e.g., QdrantClient(':memory:') in tests)."""
        self._client = client

    def get_client(self) -> QdrantClient:
        if self._client is not None:
            return self._client
        try:
            client = QdrantClient(url=self.url, api_key=self.api_key, timeout=5)
            client.get_collections()
            self._client = client
            return self._client
        except Exception as exc:
            local_path = settings.DATA_DIR / "vector_store" / "qdrant_local"
            local_path.mkdir(parents=True, exist_ok=True)
            logger.warning(
                "Qdrant server at %s unreachable (%s); using local embedded Qdrant storage at %s.",
                self.url,
                exc,
                local_path,
            )
            self._client = QdrantClient(path=str(local_path))
            return self._client

    def ensure_collection(self, vector_size: int | None = None) -> None:
        client = self.get_client()
        dim = vector_size or self.vector_size
        collections = {c.name for c in client.get_collections().collections}
        if self.collection_name not in collections:
            client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(size=dim, distance=Distance.COSINE),
            )

    def upsert_chunks(self, chunks: list[DocumentChunk], vectors: list[list[float]]) -> None:
        if not chunks:
            return
        self.ensure_collection(len(vectors[0]))
        client = self.get_client()
        points = [
            PointStruct(
                id=str(uuid.uuid5(uuid.NAMESPACE_DNS, chunk.chunk_id)),
                vector=vec,
                payload=chunk.to_payload(),
            )
            for chunk, vec in zip(chunks, vectors, strict=True)
        ]
        client.upsert(collection_name=self.collection_name, points=points)

    def delete_document(self, document_id: int) -> None:
        client = self.get_client()
        collections = {c.name for c in client.get_collections().collections}
        if self.collection_name not in collections:
            return
        client.delete(
            collection_name=self.collection_name,
            points_selector=Filter(
                must=[FieldCondition(key="document_id", match=MatchValue(value=document_id))]
            ),
        )

    def search(
        self,
        query_vector: list[float],
        top_k: int = 10,
        factory_id: int | None = None,
        machine_type: str | None = None,
        allowed_factory_ids: list[int] | None = None,
    ) -> list[dict[str, Any]]:
        client = self.get_client()
        collections = {c.name for c in client.get_collections().collections}
        if self.collection_name not in collections:
            return []

        must_conditions: list[FieldCondition] = []
        if factory_id is not None:
            must_conditions.append(
                FieldCondition(key="factory_id", match=MatchValue(value=factory_id))
            )
        if machine_type:
            must_conditions.append(
                FieldCondition(key="machine_type", match=MatchValue(value=machine_type))
            )

        query_filter = Filter(must=must_conditions) if must_conditions else None
        hits = client.search(
            collection_name=self.collection_name,
            query_vector=query_vector,
            query_filter=query_filter,
            limit=max(top_k * 2, 20),
            with_payload=True,
        )

        results: list[dict[str, Any]] = []
        for hit in hits:
            payload = dict(hit.payload or {})
            doc_factory = payload.get("factory_id")
            if (
                allowed_factory_ids is not None
                and doc_factory is not None
                and doc_factory not in allowed_factory_ids
            ):
                continue
            payload["dense_score"] = float(hit.score)
            results.append(payload)
            if len(results) >= top_k:
                break
        return results


qdrant_store = QdrantVectorStore()
