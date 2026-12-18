import json
import re
from pathlib import Path
from typing import Any

from rank_bm25 import BM25Okapi

from app.core.config import settings
from app.rag.ingestion.chunker import DocumentChunk


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9_.-]+", text.lower())


class BM25IndexStore:
    """Persistent BM25 sparse lexical index with metadata filtering and document deletion."""

    def __init__(self, index_path: Path | None = None) -> None:
        self.index_path = index_path or (settings.DATA_DIR / "vector_store" / "bm25_chunks.json")
        self._chunks: list[dict[str, Any]] = []
        self._bm25: BM25Okapi | None = None
        self._loaded = False

    def _load(self) -> None:
        if self._loaded:
            return
        if self.index_path.exists():
            try:
                self._chunks = json.loads(self.index_path.read_text(encoding="utf-8"))
            except Exception:
                self._chunks = []
        self._rebuild_bm25()
        self._loaded = True

    def _save(self) -> None:
        self.index_path.parent.mkdir(parents=True, exist_ok=True)
        self.index_path.write_text(json.dumps(self._chunks), encoding="utf-8")

    def _rebuild_bm25(self) -> None:
        if not self._chunks:
            self._bm25 = None
            return
        tokenized = [tokenize(c["content"] + " " + str(c.get("document_name", ""))) for c in self._chunks]
        self._bm25 = BM25Okapi(tokenized)

    def add_chunks(self, chunks: list[DocumentChunk]) -> None:
        self._load()
        doc_ids = {c.document_id for c in chunks}
        self._chunks = [c for c in self._chunks if c.get("document_id") not in doc_ids]
        self._chunks.extend(c.to_payload() for c in chunks)
        self._rebuild_bm25()
        self._save()

    def delete_document(self, document_id: int) -> None:
        self._load()
        self._chunks = [c for c in self._chunks if c.get("document_id") != document_id]
        self._rebuild_bm25()
        self._save()

    def search(
        self,
        query: str,
        top_k: int = 10,
        factory_id: int | None = None,
        machine_type: str | None = None,
        allowed_factory_ids: list[int] | None = None,
    ) -> list[dict[str, Any]]:
        self._load()
        if not self._bm25 or not self._chunks:
            return []

        tokens = tokenize(query)
        if not tokens:
            return []

        scores = self._bm25.get_scores(tokens)
        ranked_indices = sorted(range(len(scores)), key=lambda idx: scores[idx], reverse=True)

        results: list[dict[str, Any]] = []
        for idx in ranked_indices:
            score = float(scores[idx])
            if score <= 0.0:
                continue
            chunk = dict(self._chunks[idx])
            if factory_id is not None and chunk.get("factory_id") != factory_id:
                continue
            if machine_type and chunk.get("machine_type") != machine_type:
                continue
            doc_factory = chunk.get("factory_id")
            if (
                allowed_factory_ids is not None
                and doc_factory is not None
                and doc_factory not in allowed_factory_ids
            ):
                continue
            chunk["sparse_score"] = score
            results.append(chunk)
            if len(results) >= top_k:
                break
        return results


bm25_store = BM25IndexStore()
