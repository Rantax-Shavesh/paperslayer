"""Tests for the SQLite persistence layer."""

import sqlite3
from pathlib import Path

from src.store import Store, parse_deadline

_ENTITIES = {
    "doc_type": "parking_ticket",
    "issuer": "City of Riverton",
    "reference_id": "RV-48213-B",
    "amount": "$75.00",
    "deadline": "January 11, 2027",
    "summary": "Parking ticket from the City of Riverton.",
}


def test_store_roundtrip(tmp_path: Path) -> None:
    store = Store(tmp_path / "test.db")
    doc_id = store.save_document(filename="ticket.txt", entities=_ENTITIES)
    assert doc_id > 0

    documents = store.list_documents()
    assert len(documents) == 1
    assert documents[0]["reference_id"] == "RV-48213-B"

    letter_id = store.save_letter(document_id=doc_id, grounds=["broken meter"], letter="Dear …")
    assert letter_id > 0
    assert store.list_letters()[0]["grounds"] == "broken meter"

    items = store.deadline_items()
    assert len(items) == 1
    assert items[0]["deadline_date"] == "2027-01-11"

    store.clear_all()
    assert store.list_documents() == []
    assert store.list_letters() == []


def test_delete_document_removes_its_letters(tmp_path: Path) -> None:
    store = Store(tmp_path / "test.db")
    doc_id = store.save_document(filename="ticket.txt", entities=_ENTITIES)
    store.save_letter(document_id=doc_id, grounds=[], letter="x")
    store.delete_document(doc_id)
    assert store.list_documents() == []
    assert store.list_letters() == []


def test_deadline_items_skip_unparseable_dates(tmp_path: Path) -> None:
    store = Store(tmp_path / "test.db")
    store.save_document(filename="a.txt", entities={**_ENTITIES, "deadline": "as soon as possible"})
    assert store.deadline_items() == []


def test_documents_table_has_no_raw_text_column(tmp_path: Path) -> None:
    db = tmp_path / "test.db"
    Store(db)
    with sqlite3.connect(db) as conn:
        columns = [row[1] for row in conn.execute("PRAGMA table_info(documents)")]
    assert "raw_text" not in columns


def test_parse_deadline_variants() -> None:
    assert parse_deadline("January 11, 2027").isoformat() == "2027-01-11"  # type: ignore[union-attr]
    assert parse_deadline("January 11th, 2027").isoformat() == "2027-01-11"  # type: ignore[union-attr]
    assert parse_deadline("Jan. 11, 2027").isoformat() == "2027-01-11"  # type: ignore[union-attr]
    assert parse_deadline("11 January 2027").isoformat() == "2027-01-11"  # type: ignore[union-attr]
    assert parse_deadline("01/11/2027").isoformat() == "2027-01-11"  # type: ignore[union-attr]
    assert parse_deadline("2027-01-11").isoformat() == "2027-01-11"  # type: ignore[union-attr]
    assert parse_deadline("September 11, 2027").isoformat() == "2027-09-11"  # type: ignore[union-attr]
    assert parse_deadline("Sept. 11, 2027").isoformat() == "2027-09-11"  # type: ignore[union-attr]
    assert parse_deadline("not a date") is None
