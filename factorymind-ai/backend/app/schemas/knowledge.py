from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class KnowledgeDocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    factory_id: int | None = None
    uploaded_by_id: int | None = None
    title: str
    filename: str
    file_type: str
    machine_type: str | None = None
    document_version: str
    source: str
    chunk_count: int
    indexing_status: str
    metadata_json: dict[str, Any] | None = None
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime | None = None


class KnowledgeSearchRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=1000)
    factory_id: int | None = None
    machine_type: str | None = None
    top_k: int = Field(default=5, ge=1, le=20)
    generate_answer: bool = True


class KnowledgeSearchResult(BaseModel):
    chunk_id: str
    document_id: int
    document_name: str
    document_version: str
    factory_id: int | None = None
    machine_type: str | None = None
    page_number: int | None = None
    source: str
    content: str
    score: float
    dense_score: float | None = None
    sparse_score: float | None = None
    rerank_score: float | None = None


class KnowledgeSearchResponse(BaseModel):
    query: str
    answer: str | None = None
    evidence_sufficient: bool
    citations: list[dict[str, Any]] = Field(default_factory=list)
    results: list[KnowledgeSearchResult] = Field(default_factory=list)
