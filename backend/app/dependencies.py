"""Application-wide singletons exposed as FastAPI dependencies.

Services are expensive to construct (they open Chroma and create OpenAI
clients), so they are instantiated once and shared via ``lru_cache``.
"""

from __future__ import annotations

from functools import lru_cache

from app.services.rag_service import RAGService
from app.services.pdf_service import PDFService
from app.services.vectorstore_service import VectorStoreService


@lru_cache(maxsize=1)
def get_vectorstore_service() -> VectorStoreService:
    """Return the shared :class:`VectorStoreService` instance."""
    return VectorStoreService()


@lru_cache(maxsize=1)
def get_pdf_service() -> PDFService:
    """Return the shared :class:`PDFService` instance."""
    return PDFService()


@lru_cache(maxsize=1)
def get_rag_service() -> RAGService:
    """Return the shared :class:`RAGService` instance."""
    return RAGService(get_vectorstore_service())
