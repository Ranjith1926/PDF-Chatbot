"""Health-check endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.config import Settings, get_settings
from app.dependencies import get_vectorstore_service
from app.models.schemas import HealthResponse
from app.services.vectorstore_service import VectorStoreService

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse, summary="Liveness/readiness")
async def health(
    settings: Settings = Depends(get_settings),
    store: VectorStoreService = Depends(get_vectorstore_service),
) -> HealthResponse:
    """Return basic service status and the number of indexed vectors."""
    return HealthResponse(
        status="ok",
        app=settings.app_name,
        version=settings.app_version,
        documents_indexed=store.count(),
    )
