"""Unit tests for filesystem utilities (no external services required).

Run with:  cd backend && pytest
"""

from __future__ import annotations

import pytest

from app.utils.exceptions import InvalidFileError
from app.utils.file_utils import sanitize_filename, validate_extension


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("report.pdf", "report.pdf"),
        ("../../etc/passwd", "passwd.pdf"),           # path traversal stripped
        ("my report (final).pdf", "my_report_final_.pdf"),
        ("notes", "notes.pdf"),                        # extension appended
        ("", "document.pdf"),                          # empty -> default
    ],
)
def test_sanitize_filename(raw: str, expected: str) -> None:
    assert sanitize_filename(raw) == expected


def test_validate_extension_accepts_pdf() -> None:
    # Should not raise.
    validate_extension("doc.pdf", ["pdf"])


def test_validate_extension_rejects_other() -> None:
    with pytest.raises(InvalidFileError):
        validate_extension("malware.exe", ["pdf"])
