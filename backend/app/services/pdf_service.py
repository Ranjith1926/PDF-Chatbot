"""PDF ingestion: load pages and split them into overlapping chunks.

Uses LangChain's :class:`PyPDFLoader` (backed by ``pypdf``) for extraction and
:class:`RecursiveCharacterTextSplitter` for intelligent chunking that respects
paragraph and sentence boundaries.
"""

from __future__ import annotations

from pathlib import Path
from typing import List

from langchain_community.document_loaders import PyPDFLoader
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config import get_settings
from app.utils.exceptions import EmptyDocumentError
from app.utils.logger import get_logger

logger = get_logger(__name__)


class PDFService:
    """Convert PDF files on disk into chunked LangChain ``Document`` objects."""

    def __init__(self) -> None:
        settings = get_settings()
        # ``RecursiveCharacterTextSplitter`` tries successively smaller
        # separators (paragraph -> line -> word) so chunks stay semantically
        # coherent instead of being cut mid-sentence.
        self._splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.chunk_size,
            chunk_overlap=settings.chunk_overlap,
            separators=["\n\n", "\n", ". ", " ", ""],
            length_function=len,
        )

    def load_and_split(self, file_path: Path, source_name: str) -> List[Document]:
        """Load a PDF and return its chunked documents.

        Args:
            file_path: Path to the PDF on disk.
            source_name: Human-readable filename stored in chunk metadata and
                later surfaced as a citation.

        Returns:
            A list of chunked :class:`Document` objects with enriched metadata.

        Raises:
            EmptyDocumentError: if no extractable text is found.
        """
        logger.info("Loading PDF '%s'", source_name)

        # ``PyPDFLoader`` yields one Document per page with ``page`` metadata.
        loader = PyPDFLoader(str(file_path))
        pages: List[Document] = loader.load()

        if not pages or not any(page.page_content.strip() for page in pages):
            raise EmptyDocumentError(
                f"No extractable text found in '{source_name}'.",
                detail="The PDF may be scanned/image-only. OCR is required.",
            )

        chunks = self._splitter.split_documents(pages)

        # Normalise metadata so every chunk carries a clean source + 1-based page.
        for chunk in chunks:
            raw_page = chunk.metadata.get("page")
            chunk.metadata["source"] = source_name
            chunk.metadata["page"] = (
                int(raw_page) + 1 if isinstance(raw_page, int) else None
            )

        logger.info(
            "Split '%s' into %d chunks across %d pages",
            source_name,
            len(chunks),
            len(pages),
        )
        return chunks

    @staticmethod
    def page_count(documents: List[Document]) -> int:
        """Return the number of distinct source pages in ``documents``."""
        pages = {doc.metadata.get("page") for doc in documents}
        pages.discard(None)
        return len(pages)
