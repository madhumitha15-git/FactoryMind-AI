from dataclasses import dataclass
from typing import Any

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.rag.ingestion.extractor import ExtractedPage


@dataclass
class DocumentChunk:
    chunk_id: str
    document_id: int
    document_name: str
    factory_id: int | None
    machine_type: str | None
    page_number: int | None
    source: str
    document_version: str
    content: str

    def to_payload(self) -> dict[str, Any]:
        return {
            "chunk_id": self.chunk_id,
            "document_id": self.document_id,
            "document_name": self.document_name,
            "factory_id": self.factory_id,
            "machine_type": self.machine_type,
            "page_number": self.page_number,
            "source": self.source,
            "document_version": self.document_version,
            "content": self.content,
        }


def chunk_extracted_pages(
    pages: list[ExtractedPage],
    document_id: int,
    document_name: str,
    factory_id: int | None,
    machine_type: str | None,
    source: str,
    document_version: str,
    chunk_size: int = 700,
    chunk_overlap: int = 120,
) -> list[DocumentChunk]:
    """Split extracted document pages into overlapping chunks with full metadata."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    chunks: list[DocumentChunk] = []
    counter = 0
    for page in pages:
        splits = splitter.split_text(page.text)
        for text in splits:
            cleaned = text.strip()
            if not cleaned:
                continue
            counter += 1
            chunks.append(
                DocumentChunk(
                    chunk_id=f"doc-{document_id}-chunk-{counter}",
                    document_id=document_id,
                    document_name=document_name,
                    factory_id=factory_id,
                    machine_type=machine_type,
                    page_number=page.page_number,
                    source=source,
                    document_version=document_version,
                    content=cleaned,
                )
            )
    return chunks
