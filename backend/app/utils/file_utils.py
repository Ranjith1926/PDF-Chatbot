"""Filesystem helpers: validation, hashing and safe streaming to disk."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from fastapi import UploadFile

from app.utils.exceptions import FileTooLargeError, InvalidFileError

# 1 MiB streaming chunk — keeps memory flat for large PDFs.
_STREAM_CHUNK = 1024 * 1024
_SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")


def sanitize_filename(filename: str) -> str:
    """Return a filesystem-safe version of ``filename`` (prevents traversal)."""
    name = Path(filename or "").name  # strip any directory components
    name = _SAFE_NAME.sub("_", name).strip("._") or "document"
    if not name.lower().endswith(".pdf"):
        name = f"{name}.pdf"
    return name


def validate_extension(filename: str, allowed: list[str]) -> None:
    """Validate the file extension against the allow-list.

    Raises:
        InvalidFileError: if the extension is not permitted.
    """
    suffix = Path(filename).suffix.lower().lstrip(".")
    if suffix not in {ext.lower().lstrip(".") for ext in allowed}:
        raise InvalidFileError(
            f"Unsupported file type '.{suffix}'.",
            detail=f"Allowed types: {', '.join(allowed)}.",
        )


async def stream_to_disk(
    upload: UploadFile, destination: Path, max_bytes: int
) -> tuple[int, str]:
    """Stream an :class:`UploadFile` to ``destination`` in bounded chunks.

    The size limit is enforced while streaming, so an oversized file never has
    to be fully buffered in memory.

    Args:
        upload: The incoming multipart file.
        destination: Path the file is written to.
        max_bytes: Maximum permitted size in bytes.

    Returns:
        Tuple of ``(bytes_written, sha256_hexdigest)``.

    Raises:
        FileTooLargeError: if the stream exceeds ``max_bytes``.
    """
    hasher = hashlib.sha256()
    size = 0
    destination.parent.mkdir(parents=True, exist_ok=True)

    try:
        with destination.open("wb") as buffer:
            while True:
                chunk = await upload.read(_STREAM_CHUNK)
                if not chunk:
                    break
                size += len(chunk)
                if size > max_bytes:
                    raise FileTooLargeError(
                        "File exceeds the maximum allowed size.",
                        detail=f"Limit is {max_bytes // (1024 * 1024)} MB.",
                    )
                hasher.update(chunk)
                buffer.write(chunk)
    except FileTooLargeError:
        destination.unlink(missing_ok=True)
        raise
    finally:
        await upload.close()

    return size, hasher.hexdigest()
