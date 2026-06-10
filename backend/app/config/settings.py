"""Application settings loaded from environment variables / .env file.

All runtime configuration lives here so the rest of the codebase never reads
``os.environ`` directly. Values are validated and typed via pydantic-settings.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Annotated, List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Strongly-typed application configuration.

    Environment variables override the defaults below. A local ``.env`` file is
    loaded automatically (see :class:`SettingsConfigDict`).
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- OpenAI / LLM -----------------------------------------------------
    openai_api_key: str = Field(..., description="OpenAI API key (required).")
    embedding_model: str = Field(
        "text-embedding-3-small",
        description="OpenAI embedding model used to vectorise chunks.",
    )
    chat_model: str = Field(
        "gpt-4o-mini",
        description="OpenAI chat completion model used to generate answers.",
    )
    temperature: float = Field(0.0, ge=0.0, le=2.0)

    # --- Text chunking ----------------------------------------------------
    chunk_size: int = Field(1000, ge=100, description="Characters per chunk.")
    chunk_overlap: int = Field(200, ge=0, description="Overlap between chunks.")

    # --- Retrieval --------------------------------------------------------
    top_k: int = Field(4, ge=1, le=20, description="Number of chunks retrieved.")

    # --- Storage ----------------------------------------------------------
    chroma_dir: str = Field("./chroma_db", description="Chroma persistence dir.")
    data_dir: str = Field("./data", description="Uploaded PDF storage dir.")
    collection_name: str = Field("pdf_documents")

    # --- Upload limits / security ----------------------------------------
    max_file_size_mb: int = Field(25, ge=1, le=200)
    # ``NoDecode`` stops pydantic-settings from JSON-parsing the env value so
    # our ``_split_csv`` validator can accept a plain comma-separated string.
    allowed_extensions: Annotated[List[str], NoDecode] = Field(
        default_factory=lambda: ["pdf"]
    )

    # --- API / app --------------------------------------------------------
    app_name: str = Field("PDF Chatbot API")
    app_version: str = Field("1.0.0")
    api_prefix: str = Field("/api")
    cors_origins: Annotated[List[str], NoDecode] = Field(
        default_factory=lambda: ["*"]
    )
    log_level: str = Field("INFO")

    # ---------------------------------------------------------------------
    @field_validator("allowed_extensions", "cors_origins", mode="before")
    @classmethod
    def _split_csv(cls, value: object) -> object:
        """Allow comma-separated strings in the environment for list fields."""
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @property
    def max_file_size_bytes(self) -> int:
        """Maximum allowed upload size expressed in bytes."""
        return self.max_file_size_mb * 1024 * 1024

    @property
    def chroma_path(self) -> Path:
        """Absolute, resolved path to the Chroma persistence directory."""
        return Path(self.chroma_dir).expanduser().resolve()

    @property
    def data_path(self) -> Path:
        """Absolute, resolved path to the uploaded-document directory."""
        return Path(self.data_dir).expanduser().resolve()

    def ensure_directories(self) -> None:
        """Create the storage directories if they do not yet exist."""
        self.chroma_path.mkdir(parents=True, exist_ok=True)
        self.data_path.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached :class:`Settings` instance (single source of truth)."""
    settings = Settings()  # type: ignore[call-arg]
    settings.ensure_directories()
    return settings
