from dataclasses import dataclass
from pathlib import Path

from docx import Document as DocxDocument
from pypdf import PdfReader

from app.core.exceptions import AppError


@dataclass
class ExtractedPage:
    page_number: int | None
    text: str


def extract_text_from_file(file_path: Path, file_type: str) -> list[ExtractedPage]:
    """Extract text and page numbers (where available) from PDF, DOCX, TXT, or Markdown."""
    ext = file_type.lower().lstrip(".")
    if ext == "pdf":
        reader = PdfReader(str(file_path))
        pages: list[ExtractedPage] = []
        for idx, page in enumerate(reader.pages, start=1):
            txt = (page.extract_text() or "").strip()
            if txt:
                pages.append(ExtractedPage(page_number=idx, text=txt))
        if not pages:
            raise AppError("PDF contains no extractable text.", 400, "empty_document")
        return pages

    if ext == "docx":
        doc = DocxDocument(str(file_path))
        blocks = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    blocks.append(row_text)
        joined = "\n\n".join(blocks).strip()
        if not joined:
            raise AppError("DOCX contains no extractable text.", 400, "empty_document")
        return [ExtractedPage(page_number=None, text=joined)]

    if ext in {"txt", "md", "markdown"}:
        content = file_path.read_text(encoding="utf-8", errors="ignore").strip()
        if not content:
            raise AppError("Text document is empty.", 400, "empty_document")
        # Detect explicit "### Page N" section markers if present in technical manuals
        if "### Page " in content:
            sections = content.split("### Page ")
            pages = []
            for sec in sections:
                sec = sec.strip()
                if not sec:
                    continue
                first_line = sec.splitlines()[0]
                page_num = None
                digits = "".join(ch for ch in first_line.split()[0] if ch.isdigit()) if first_line.split() else ""
                if digits:
                    page_num = int(digits)
                pages.append(ExtractedPage(page_number=page_num, text=sec))
            if pages:
                return pages
        return [ExtractedPage(page_number=None, text=content)]

    raise AppError(f"Unsupported knowledge document type: {file_type}", 400, "unsupported_file_type")
