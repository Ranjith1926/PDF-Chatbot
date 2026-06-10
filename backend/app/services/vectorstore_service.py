"""ChromaDB-backed vector store wrapper.

Encapsulates embedding generation (OpenAI) and persistent vector storage
(Chroma). A small JSON registry tracks ingested files so duplicate uploads can
be detected and the document list can be reported without scanning Chroma.
"""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Dict, List, Tuple

import openai
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.vectorstores import VectorStoreRetriever
from langchain_openai import OpenAIEmbeddings

from app.config import get_settings
from app.models.schemas import Citation, DocumentInfo
from app.utils.exceptions import OpenAIAuthError, OpenAIQuotaError, VectorStoreError
from app.utils.logger import get_logger

logger = get_logger(__name__)


class VectorStoreService:
    """Thin, thread-safe facade over a persistent Chroma collection."""

    def __init__(self) -> None:
        self._settings = get_settings()
        self._lock = threading.Lock()
        self._registry_path = self._settings.data_path / "registry.json"

        logger.info(
            "Initialising Chroma store at '%s' (collection='%s')",
            self._settings.chroma_path,
            self._settings.collection_name,
        )

        self._embeddings = OpenAIEmbeddings(
            model=self._settings.embedding_model,
            api_key=self._settings.openai_api_key,
        )
        self._store = Chroma(
            collection_name=self._settings.collection_name,
            embedding_function=self._embeddings,
            persist_directory=str(self._settings.chroma_path),
        )
        self._registry: Dict[str, dict] = self._load_registry()

    # ------------------------------------------------------------------ #
    # Registry helpers (duplicate detection + document listing)
    # ------------------------------------------------------------------ #
    def _load_registry(self) -> Dict[str, dict]:
        if self._registry_path.exists():
            try:
                return json.loads(self._registry_path.read_text("utf-8"))
            except (json.JSONDecodeError, OSError) as exc:  # pragma: no cover
                logger.warning("Could not read registry: %s", exc)
        return {}

    def _save_registry(self) -> None:
        try:
            self._registry_path.write_text(
                json.dumps(self._registry, indent=2), encoding="utf-8"
            )
        except OSError as exc:  # pragma: no cover
            logger.warning("Could not persist registry: %s", exc)

    def is_duplicate(self, file_hash: str) -> bool:
        """Return ``True`` if a file with this content hash is already indexed."""
        return file_hash in self._registry

    # ------------------------------------------------------------------ #
    # Write path
    # ------------------------------------------------------------------ #
    def add_documents(
        self, documents: List[Document], file_hash: str, filename: str, pages: int
    ) -> int:
        """Embed and persist ``documents``; record them in the registry.

        Returns:
            The number of chunks added.

        Raises:
            VectorStoreError: on any embedding/persistence failure.
        """
        if not documents:
            return 0
        try:
            with self._lock:
                self._store.add_documents(documents)
                self._registry[file_hash] = {
                    "filename": filename,
                    "pages": pages,
                    "chunks": len(documents),
                }
                self._save_registry()
        except openai.AuthenticationError as exc:
            logger.error("OpenAI auth failed while embedding '%s'", filename)
            raise OpenAIAuthError(
                "OpenAI authentication failed — check your OPENAI_API_KEY.",
                detail=str(exc),
            ) from exc
        except openai.RateLimitError as exc:
            # 429 covers both rate limiting and 'insufficient_quota' (no credits).
            logger.error("OpenAI quota/rate limit hit while embedding '%s'", filename)
            raise OpenAIQuotaError(
                "OpenAI quota exceeded or rate-limited. Add credits/billing at "
                "platform.openai.com/account/billing, or use a funded API key.",
                detail=str(exc),
            ) from exc
        except Exception as exc:  # noqa: BLE001 - surface as domain error
            logger.exception("Failed to add documents for '%s'", filename)
            raise VectorStoreError(
                "Failed to store document embeddings.", detail=str(exc)
            ) from exc

        logger.info("Indexed %d chunks for '%s'", len(documents), filename)
        return len(documents)

    # ------------------------------------------------------------------ #
    # Read path
    # ------------------------------------------------------------------ #
    def as_retriever(self) -> VectorStoreRetriever:
        """Return a similarity-search retriever configured with ``top_k``."""
        return self._store.as_retriever(
            search_type="similarity",
            search_kwargs={"k": self._settings.top_k},
        )

    def similarity_search(self, query: str) -> List[Tuple[Document, float]]:
        """Run a raw similarity search returning ``(document, distance)`` pairs."""
        try:
            return self._store.similarity_search_with_score(
                query, k=self._settings.top_k
            )
        except Exception as exc:  # noqa: BLE001
            raise VectorStoreError("Similarity search failed.", detail=str(exc)) from exc

    @staticmethod
    def to_citations(results: List[Tuple[Document, float]]) -> List[Citation]:
        """Convert search results into API citation objects."""
        citations: List[Citation] = []
        for doc, score in results:
            snippet = doc.page_content.strip().replace("\n", " ")
            citations.append(
                Citation(
                    source=doc.metadata.get("source", "unknown"),
                    page=doc.metadata.get("page"),
                    snippet=(snippet[:300] + "…") if len(snippet) > 300 else snippet,
                    score=round(float(score), 4),
                )
            )
        return citations

    # ------------------------------------------------------------------ #
    # Introspection / maintenance
    # ------------------------------------------------------------------ #
    def count(self) -> int:
        """Return the number of vectors currently stored."""
        try:
            return self._store._collection.count()  # noqa: SLF001
        except Exception:  # noqa: BLE001 - count is best-effort
            return sum(item.get("chunks", 0) for item in self._registry.values())

    def list_documents(self) -> List[DocumentInfo]:
        """Return metadata for every ingested document."""
        return [
            DocumentInfo(
                filename=item["filename"],
                pages=item.get("pages", 0),
                chunks=item.get("chunks", 0),
            )
            for item in self._registry.values()
        ]

    def is_empty(self) -> bool:
        """Return ``True`` when no documents have been indexed yet."""
        return not self._registry and self.count() == 0

    def reset(self) -> None:
        """Delete the entire collection and clear the registry."""
        with self._lock:
            try:
                self._store.delete_collection()
            except Exception as exc:  # noqa: BLE001
                raise VectorStoreError(
                    "Failed to reset vector store.", detail=str(exc)
                ) from exc
            # Recreate an empty collection so the service stays usable.
            self._store = Chroma(
                collection_name=self._settings.collection_name,
                embedding_function=self._embeddings,
                persist_directory=str(self._settings.chroma_path),
            )
            self._registry.clear()
            self._save_registry()
        logger.info("Vector store reset complete")
