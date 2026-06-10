"""Chat endpoint — ask questions grounded in the uploaded PDFs."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.dependencies import get_rag_service
from app.models.schemas import ChatRequest, ChatResponse
from app.services.rag_service import RAGService

router = APIRouter(tags=["chat"])


@router.post("/chat", response_model=ChatResponse, summary="Ask a question")
async def chat(
    request: ChatRequest,
    rag_service: RAGService = Depends(get_rag_service),
) -> ChatResponse:
    """Answer a question using RAG over the indexed documents.

    The answer is grounded strictly in retrieved context and accompanied by
    source citations (filename + page + snippet). Conversation memory is keyed
    on ``session_id``.
    """
    return await rag_service.answer(request.question, request.session_id)


@router.delete("/chat/{session_id}", summary="Clear a conversation's memory")
async def clear_chat(
    session_id: str,
    rag_service: RAGService = Depends(get_rag_service),
) -> dict[str, str]:
    """Forget the chat history for a single session."""
    rag_service.clear_memory(session_id)
    return {"message": f"Memory cleared for session '{session_id}'."}
