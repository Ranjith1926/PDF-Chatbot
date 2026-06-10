"""Document management endpoints: list ingested docs and reset the store."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.dependencies import get_rag_service, get_vectorstore_service
from app.models.schemas import DocumentListResponse
from app.services.rag_service import RAGService
from app.services.vectorstore_service import VectorStoreService

router = APIRouter(tags=["documents"])


@router.get("/documents", response_model=DocumentListResponse, summary="List documents")
async def list_documents(
    store: VectorStoreService = Depends(get_vectorstore_service),
) -> DocumentListResponse:
    """Return metadata for every document currently indexed."""
    docs = store.list_documents()
    return DocumentListResponse(documents=docs, count=len(docs))


@router.delete("/documents", summary="Reset the knowledge base")
async def reset_documents(
    store: VectorStoreService = Depends(get_vectorstore_service),
    rag_service: RAGService = Depends(get_rag_service),
) -> dict[str, str]:
    """Delete all indexed documents and rebuild the retrieval chain."""
    store.reset()
    rag_service.rebuild()
    return {"message": "Knowledge base cleared."}
