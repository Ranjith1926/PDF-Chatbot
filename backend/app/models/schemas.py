"""Request and response data models (the API contract).

These pydantic models are used by FastAPI for validation, serialisation and
automatic OpenAPI documentation.
"""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Chat
# ---------------------------------------------------------------------------
class ChatRequest(BaseModel):
    """Incoming chat question."""

    question: str = Field(..., min_length=1, max_length=4000, description="User question.")
    session_id: str = Field(
        "default",
        description="Conversation id used to keep per-user chat memory.",
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "question": "What is the refund policy?",
                "session_id": "user-123",
            }
        }
    }


class Citation(BaseModel):
    """A single source reference returned alongside an answer."""

    source: str = Field(..., description="Originating PDF filename.")
    page: Optional[int] = Field(None, description="1-based page number (if known).")
    snippet: str = Field(..., description="Relevant chunk of text from the source.")
    score: Optional[float] = Field(
        None, description="Similarity distance (lower == closer)."
    )


class ChatResponse(BaseModel):
    """Answer plus the citations that support it."""

    answer: str
    citations: List[Citation] = Field(default_factory=list)
    session_id: str


# ---------------------------------------------------------------------------
# Upload
# ---------------------------------------------------------------------------
class UploadedFileResult(BaseModel):
    """Per-file result of an upload/ingest operation."""

    filename: str
    status: str = Field(..., description="'ingested', 'duplicate' or 'failed'.")
    chunks: int = 0
    pages: int = 0
    detail: Optional[str] = None


class UploadResponse(BaseModel):
    """Aggregate response for a (possibly multi-file) upload."""

    message: str
    files: List[UploadedFileResult] = Field(default_factory=list)
    total_chunks_added: int = 0


# ---------------------------------------------------------------------------
# Documents
# ---------------------------------------------------------------------------
class DocumentInfo(BaseModel):
    """Metadata about an ingested document."""

    filename: str
    pages: int = 0
    chunks: int = 0


class DocumentListResponse(BaseModel):
    """List of documents currently held in the vector store."""

    documents: List[DocumentInfo] = Field(default_factory=list)
    count: int = 0


# ---------------------------------------------------------------------------
# Misc
# ---------------------------------------------------------------------------
class HealthResponse(BaseModel):
    """Service health/status payload."""

    status: str = "ok"
    app: str
    version: str
    documents_indexed: int = 0


class ErrorResponse(BaseModel):
    """Uniform error envelope returned by exception handlers."""

    error: str
    detail: Optional[str] = None
