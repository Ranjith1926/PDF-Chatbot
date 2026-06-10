"""PDF upload & ingestion endpoint.

Accepts one or many PDFs, validates them, streams them to disk, extracts and
chunks text, then stores embeddings in Chroma. Duplicate uploads (identical
content) are detected via SHA-256 and skipped.
"""

from __future__ import annotations

import asyncio
from typing import List

from fastapi import APIRouter, Depends, File, UploadFile

from app.config import Settings, get_settings
from app.dependencies import get_pdf_service, get_vectorstore_service
from app.models.schemas import UploadedFileResult, UploadResponse
from app.services.pdf_service import PDFService
from app.services.vectorstore_service import VectorStoreService
from app.utils.exceptions import PDFChatbotError
from app.utils.file_utils import sanitize_filename, stream_to_disk, validate_extension
from app.utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter(tags=["upload"])


@router.post("/upload", response_model=UploadResponse, summary="Upload PDF(s)")
async def upload_pdfs(
    files: List[UploadFile] = File(..., description="One or more PDF files."),
    settings: Settings = Depends(get_settings),
    pdf_service: PDFService = Depends(get_pdf_service),
    store: VectorStoreService = Depends(get_vectorstore_service),
) -> UploadResponse:
    """Ingest the uploaded PDFs and return a per-file ingestion report."""
    results: List[UploadedFileResult] = []
    total_chunks = 0

    for upload in files:
        result = await _ingest_one(upload, settings, pdf_service, store)
        results.append(result)
        total_chunks += result.chunks

    ingested = sum(1 for r in results if r.status == "ingested")
    return UploadResponse(
        message=f"Processed {len(results)} file(s); {ingested} ingested.",
        files=results,
        total_chunks_added=total_chunks,
    )


async def _ingest_one(
    upload: UploadFile,
    settings: Settings,
    pdf_service: PDFService,
    store: VectorStoreService,
) -> UploadedFileResult:
    """Validate, persist and index a single uploaded file (never raises)."""
    filename = sanitize_filename(upload.filename or "document.pdf")
    try:
        validate_extension(filename, settings.allowed_extensions)

        destination = settings.data_path / filename
        size, file_hash = await stream_to_disk(
            upload, destination, settings.max_file_size_bytes
        )

        # Skip files whose content has already been indexed.
        if store.is_duplicate(file_hash):
            logger.info("Skipping duplicate upload '%s'", filename)
            return UploadedFileResult(
                filename=filename,
                status="duplicate",
                detail="Identical content already indexed.",
            )

        # CPU-bound parsing/splitting runs in a thread to keep the event loop free.
        documents = await asyncio.to_thread(
            pdf_service.load_and_split, destination, filename
        )
        pages = pdf_service.page_count(documents)

        added = await asyncio.to_thread(
            store.add_documents, documents, file_hash, filename, pages
        )
        logger.info("Ingested '%s' (%d bytes, %d chunks)", filename, size, added)

        return UploadedFileResult(
            filename=filename, status="ingested", chunks=added, pages=pages
        )

    except PDFChatbotError as exc:
        logger.warning("Failed to ingest '%s': %s", filename, exc.message)
        return UploadedFileResult(
            filename=filename, status="failed", detail=exc.message
        )
    except Exception as exc:  # noqa: BLE001 - report, don't crash the batch
        logger.exception("Unexpected error ingesting '%s'", filename)
        return UploadedFileResult(
            filename=filename, status="failed", detail=str(exc)
        )
