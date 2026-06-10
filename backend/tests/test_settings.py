"""Unit tests for settings parsing."""

from __future__ import annotations

from app.config.settings import Settings


def test_csv_list_parsing(monkeypatch) -> None:
    """Comma-separated env values are parsed into lists."""
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setenv("ALLOWED_EXTENSIONS", "pdf, txt")
    monkeypatch.setenv("CORS_ORIGINS", "http://a.com, http://b.com")

    settings = Settings()  # type: ignore[call-arg]

    assert settings.allowed_extensions == ["pdf", "txt"]
    assert settings.cors_origins == ["http://a.com", "http://b.com"]
    assert settings.max_file_size_bytes == settings.max_file_size_mb * 1024 * 1024
