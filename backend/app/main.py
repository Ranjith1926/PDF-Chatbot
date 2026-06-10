"""FastAPI application entrypoint.

Run locally with:
    uvicorn app.main:app --reload --port 8000
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.dependencies import (
    get_pdf_service,
    get_rag_service,
    get_vectorstore_service,
)
from app.models.schemas import ErrorResponse
from app.routes import chat, documents, health, upload
from app.utils.exceptions import PDFChatbotError
from app.utils.logger import configure_logging, get_logger

settings = get_settings()
configure_logging(settings.log_level)
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Warm up heavy singletons on startup so the first request is fast."""
    logger.info("Starting %s v%s", settings.app_name, settings.app_version)
    settings.ensure_directories()
    # Eagerly construct services (opens Chroma, creates OpenAI clients).
    get_vectorstore_service()
    get_pdf_service()
    get_rag_service()
    logger.info("Startup complete — ready to serve requests")
    yield
    logger.info("Shutting down")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Production-ready RAG chatbot over your PDF documents.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------------------------------------------------------- #
# Exception handlers — translate domain errors into clean JSON responses.
# --------------------------------------------------------------------------- #
@app.exception_handler(PDFChatbotError)
async def handle_domain_error(request: Request, exc: PDFChatbotError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content=ErrorResponse(error=exc.message, detail=exc.detail).model_dump(),
    )


@app.exception_handler(Exception)
async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content=ErrorResponse(
            error="Internal server error.", detail=str(exc)
        ).model_dump(),
    )


# --------------------------------------------------------------------------- #
# Routers
# --------------------------------------------------------------------------- #
api = settings.api_prefix
app.include_router(health.router, prefix=api)
app.include_router(upload.router, prefix=api)
app.include_router(chat.router, prefix=api)
app.include_router(documents.router, prefix=api)


@app.get("/", tags=["root"], summary="Service banner")
async def root() -> dict[str, str]:
    """Friendly root route pointing at the docs."""
    return {
        "service": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
    }
