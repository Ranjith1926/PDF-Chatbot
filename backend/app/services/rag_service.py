"""Retrieval-Augmented Generation pipeline.

Wires together:
  * a *history-aware retriever* (rewrites follow-up questions into standalone
    queries using chat history),
  * a *stuff documents* chain (injects retrieved chunks into the prompt), and
  * per-session chat memory.

The QA prompt forces the model to answer strictly from the retrieved context.
"""

from __future__ import annotations

from typing import Dict, List

from langchain.chains import create_history_aware_retriever, create_retrieval_chain
from langchain.chains.combine_documents import create_stuff_documents_chain
from langchain_community.chat_message_histories import ChatMessageHistory
from langchain_core.chat_history import BaseChatMessageHistory
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables import Runnable
from langchain_core.runnables.history import RunnableWithMessageHistory
from langchain_openai import ChatOpenAI

from app.config import get_settings
from app.models.schemas import ChatResponse, Citation
from app.services.vectorstore_service import VectorStoreService
from app.utils.exceptions import RetrievalError
from app.utils.logger import get_logger

logger = get_logger(__name__)

NO_ANSWER = "I could not find this information in the uploaded documents."

# Reformulates a follow-up question into a standalone one using chat history.
_CONTEXTUALIZE_PROMPT = (
    "Given a chat history and the latest user question which might reference "
    "context in the chat history, formulate a standalone question which can be "
    "understood without the chat history. Do NOT answer the question, just "
    "reformulate it if needed and otherwise return it as is."
)

# The answering prompt — strictly grounded in retrieved context.
_QA_PROMPT = (
    "You are a helpful assistant that answers questions using ONLY the context "
    "extracted from the user's uploaded PDF documents.\n"
    "Rules:\n"
    "1. Answer strictly and only from the context below.\n"
    "2. If the answer is not present in the context, reply with exactly: "
    f'"{NO_ANSWER}"\n'
    "3. Do not invent facts, citations or page numbers.\n"
    "4. Be concise and accurate.\n\n"
    "Context:\n{context}"
)


class RAGService:
    """Conversational RAG chain with per-session memory and citations."""

    def __init__(self, vectorstore: VectorStoreService) -> None:
        settings = get_settings()
        self._vectorstore = vectorstore
        self._histories: Dict[str, BaseChatMessageHistory] = {}

        self._llm = ChatOpenAI(
            model=settings.chat_model,
            temperature=settings.temperature,
            api_key=settings.openai_api_key,
        )
        self._chain = self._build_chain()

    # ------------------------------------------------------------------ #
    # Chain construction
    # ------------------------------------------------------------------ #
    def _build_chain(self) -> Runnable:
        retriever = self._vectorstore.as_retriever()

        contextualize_prompt = ChatPromptTemplate.from_messages(
            [
                ("system", _CONTEXTUALIZE_PROMPT),
                MessagesPlaceholder("chat_history"),
                ("human", "{input}"),
            ]
        )
        history_aware_retriever = create_history_aware_retriever(
            self._llm, retriever, contextualize_prompt
        )

        qa_prompt = ChatPromptTemplate.from_messages(
            [
                ("system", _QA_PROMPT),
                MessagesPlaceholder("chat_history"),
                ("human", "{input}"),
            ]
        )
        qa_chain = create_stuff_documents_chain(self._llm, qa_prompt)
        rag_chain = create_retrieval_chain(history_aware_retriever, qa_chain)

        # Wrap the chain so chat history is injected/persisted automatically.
        return RunnableWithMessageHistory(
            rag_chain,
            self._get_history,
            input_messages_key="input",
            history_messages_key="chat_history",
            output_messages_key="answer",
        )

    def _get_history(self, session_id: str) -> BaseChatMessageHistory:
        """Return (creating if needed) the chat history for ``session_id``.

        Note: in-process memory is fine for a single worker. For multi-worker /
        multi-instance deployments back this with Redis (see README → Scaling).
        """
        if session_id not in self._histories:
            self._histories[session_id] = ChatMessageHistory()
        return self._histories[session_id]

    # ------------------------------------------------------------------ #
    # Public API
    # ------------------------------------------------------------------ #
    async def answer(self, question: str, session_id: str) -> ChatResponse:
        """Answer ``question`` for ``session_id`` and attach source citations."""
        if self._vectorstore.is_empty():
            return ChatResponse(
                answer="No documents have been uploaded yet. Please upload a PDF "
                "to get started.",
                citations=[],
                session_id=session_id,
            )

        try:
            result = await self._chain.ainvoke(
                {"input": question},
                config={"configurable": {"session_id": session_id}},
            )
        except Exception as exc:  # noqa: BLE001
            logger.exception("RAG pipeline failed")
            raise RetrievalError("Failed to generate an answer.", detail=str(exc)) from exc

        answer = (result.get("answer") or "").strip()
        citations = self._build_citations(result.get("context", []), answer)

        logger.info(
            "Answered session=%s (%d citations)", session_id, len(citations)
        )
        return ChatResponse(answer=answer, citations=citations, session_id=session_id)

    @staticmethod
    def _build_citations(context_docs: List, answer: str) -> List[Citation]:
        """Derive citations from retrieved context (suppressed for no-answer)."""
        if not answer or answer.strip() == NO_ANSWER:
            return []

        citations: List[Citation] = []
        seen: set[tuple[str, object]] = set()
        for doc in context_docs:
            source = doc.metadata.get("source", "unknown")
            page = doc.metadata.get("page")
            key = (source, page)
            if key in seen:
                continue
            seen.add(key)
            snippet = doc.page_content.strip().replace("\n", " ")
            citations.append(
                Citation(
                    source=source,
                    page=page,
                    snippet=(snippet[:300] + "…") if len(snippet) > 300 else snippet,
                    score=None,
                )
            )
        return citations

    def clear_memory(self, session_id: str) -> None:
        """Forget the conversation history for a single session."""
        self._histories.pop(session_id, None)

    def rebuild(self) -> None:
        """Rebuild the chain (e.g. after the vector store is reset)."""
        self._chain = self._build_chain()
