import hashlib
from collections.abc import Iterable
from pathlib import Path

from fastapi import UploadFile, status

from app.core.config import settings
from app.core.exceptions import AppError


async def read_and_validate_upload(
    file: UploadFile,
    allowed_extensions: Iterable[str],
    max_mb: int = settings.MAX_UPLOAD_SIZE_MB,
) -> tuple[bytes, str, str]:
    """Read uploaded file safely, validate extension & size limit, and compute SHA-256 hash."""
    if not file.filename:
        raise AppError("Uploaded file must have a valid filename.", status.HTTP_400_BAD_REQUEST)

    ext = Path(file.filename).suffix.lower()
    allowed = {e.lower() for e in allowed_extensions}
    if ext not in allowed:
        raise AppError(
            f"Unsupported file extension '{ext}'. Allowed: {', '.join(sorted(allowed))}",
            status.HTTP_400_BAD_REQUEST,
        )

    content = await file.read()
    if not content:
        raise AppError("Uploaded file is empty.", status.HTTP_400_BAD_REQUEST)

    max_bytes = max_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise AppError(
            f"File exceeds maximum allowed size of {max_mb} MB.",
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
        )

    file_hash = hashlib.sha256(content).hexdigest()
    return content, ext, file_hash
