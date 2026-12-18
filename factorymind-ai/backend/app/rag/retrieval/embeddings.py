import hashlib
import math
from typing import Protocol

from app.core.config import settings
from app.core.logging import logger


class EmbeddingProvider(Protocol):
    dimension: int

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


class SentenceTransformerEmbedder:
    """Lazy-loaded Sentence Transformers embedder with deterministic fallback if offline."""

    def __init__(self, model_name: str = settings.EMBEDDING_MODEL) -> None:
        self.model_name = model_name
        self.dimension = 384
        self._model = None
        self._use_fallback = False

    def _ensure_model(self) -> None:
        if self._model is not None or self._use_fallback:
            return
        try:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(self.model_name)
            dim = self._model.get_sentence_embedding_dimension()
            if dim:
                self.dimension = int(dim)
        except Exception as exc:
            logger.warning(
                "Could not load SentenceTransformer '%s' (%s); using deterministic hash-projection fallback.",
                self.model_name,
                exc,
            )
            self._use_fallback = True

    def _fallback_embed(self, text: str) -> list[float]:
        vec = [0.0] * self.dimension
        tokens = [t for t in text.lower().split() if t]
        if not tokens:
            return vec
        for tok in tokens:
            digest = hashlib.sha256(tok.encode("utf-8")).digest()
            idx = int.from_bytes(digest[:4], "big") % self.dimension
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vec[idx] += sign
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        self._ensure_model()
        if self._use_fallback or self._model is None:
            return [self._fallback_embed(t) for t in texts]
        vectors = self._model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return [v.tolist() for v in vectors]

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]


embedding_provider = SentenceTransformerEmbedder()
