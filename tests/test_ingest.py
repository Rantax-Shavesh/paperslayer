"""Tests for file ingestion."""

import pytest

import src.ingest as ingest
from src.ingest import IngestError, extract_text


def test_reads_text_files() -> None:
    assert extract_text("note.TXT", b"hello") == "hello"


def test_rejects_unsupported_type() -> None:
    with pytest.raises(IngestError):
        extract_text("photo.png", b"\x89PNG")


def test_rejects_broken_pdf() -> None:
    with pytest.raises(IngestError):
        extract_text("broken.pdf", b"%PDF-1.4 not really a pdf")


def test_rejects_oversized_file(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ingest, "MAX_UPLOAD_BYTES", 4)
    with pytest.raises(IngestError):
        extract_text("big.txt", b"12345")
