"""Domain-specific exceptions used across the backend.

Keeping these separate lets route handlers translate them into clean HTTP
responses without leaking stack traces to clients.
"""

from __future__ import annotations


class PDFChatbotError(Exception):
    """Base class for all application errors."""

    status_code: int = 500

    def __init__(self, message: str, detail: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.detail = detail


class InvalidFileError(PDFChatbotError):
    """Raised when an uploaded file fails validation (type/extension)."""

    status_code = 400


class FileTooLargeError(PDFChatbotError):
    """Raised when an uploaded file exceeds the configured size limit."""

    status_code = 413


class EmptyDocumentError(PDFChatbotError):
    """Raised when a PDF contains no extractable text."""

    status_code = 422


class OpenAIAuthError(PDFChatbotError):
    """Raised when OpenAI rejects the API key (401)."""

    status_code = 401


class OpenAIQuotaError(PDFChatbotError):
    """Raised when OpenAI returns 429 (rate limit or insufficient quota)."""

    status_code = 429


class VectorStoreError(PDFChatbotError):
    """Raised on vector-store read/write failures."""

    status_code = 500


class RetrievalError(PDFChatbotError):
    """Raised when the RAG pipeline fails to produce an answer."""

    status_code = 500
