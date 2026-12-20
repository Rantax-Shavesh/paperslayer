"""SQLite persistence for analyzed documents and drafted letters."""

from __future__ import annotations

import os
import re
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path
from typing import Any

DEFAULT_DB = Path(__file__).resolve().parent.parent / "data" / "paperslayer.db"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    filename TEXT NOT NULL DEFAULT '',
    doc_type TEXT NOT NULL DEFAULT '',
    issuer TEXT NOT NULL DEFAULT '',
    reference_id TEXT NOT NULL DEFAULT '',
    amount TEXT NOT NULL DEFAULT '',
    deadline TEXT NOT NULL DEFAULT '',
    summary TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS letters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id INTEGER,
    created_at TEXT NOT NULL,
    grounds TEXT NOT NULL DEFAULT '',
    letter TEXT NOT NULL,
    FOREIGN KEY (document_id) REFERENCES documents (id)
);
"""

_DATE_FORMATS = (
    "%B %d, %Y",
    "%b %d, %Y",
    "%d %B %Y",
    "%d %b %Y",
    "%m/%d/%Y",
    "%Y-%m-%d",
    "%d/%m/%Y",
)


def parse_deadline(text: str) -> date | None:
    """Best-effort parse of a deadline string into a date."""
    cleaned = text.strip()
    cleaned = re.sub(r"(?<=\d)(st|nd|rd|th)\b", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\bSept(?!ember)\.?", "Sep", cleaned)
    cleaned = re.sub(r"\b(Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\.", r"\1", cleaned)
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(cleaned, fmt).date()
        except ValueError:
            continue
    return None


class Store:
    """Small SQLite wrapper with one connection per operation."""

    def __init__(self, path: Path | None = None) -> None:
        env_path = os.getenv("PAPERSLAYER_DB")
        self.path = path or (Path(env_path) if env_path else DEFAULT_DB)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._session() as conn:
            conn.executescript(_SCHEMA)

    @contextmanager
    def _session(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def save_document(self, *, filename: str, entities: dict[str, Any]) -> int:
        """Persist the derived facts of an analyzed document (never the raw text)."""
        with self._session() as conn:
            cursor = conn.execute(
                "INSERT INTO documents "
                "(created_at, filename, doc_type, issuer, reference_id, amount, deadline, summary) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    datetime.now().isoformat(timespec="seconds"),
                    filename,
                    str(entities.get("doc_type", "")),
                    str(entities.get("issuer", "")),
                    str(entities.get("reference_id", "")),
                    str(entities.get("amount", "")),
                    str(entities.get("deadline", "")),
                    str(entities.get("summary", "")),
                ),
            )
            return int(cursor.lastrowid or 0)

    def save_letter(self, *, document_id: int | None, grounds: list[str], letter: str) -> int:
        """Persist a drafted response letter."""
        with self._session() as conn:
            cursor = conn.execute(
                "INSERT INTO letters (document_id, created_at, grounds, letter) VALUES (?, ?, ?, ?)",
                (
                    document_id,
                    datetime.now().isoformat(timespec="seconds"),
                    "; ".join(grounds),
                    letter,
                ),
            )
            return int(cursor.lastrowid or 0)

    def list_documents(self) -> list[dict[str, Any]]:
        """All analyzed documents, newest first."""
        with self._session() as conn:
            rows = conn.execute("SELECT * FROM documents ORDER BY id DESC").fetchall()
        return [dict(row) for row in rows]

    def list_letters(self) -> list[dict[str, Any]]:
        """All saved letters, newest first."""
        with self._session() as conn:
            rows = conn.execute("SELECT * FROM letters ORDER BY id DESC").fetchall()
        return [dict(row) for row in rows]

    def deadline_items(self) -> list[dict[str, Any]]:
        """Documents with a parseable deadline, soonest first, plus days remaining."""
        items: list[dict[str, Any]] = []
        for doc in self.list_documents():
            parsed = parse_deadline(str(doc.get("deadline") or ""))
            if parsed is None:
                continue
            entry = dict(doc)
            entry["deadline_date"] = parsed.isoformat()
            entry["days_left"] = (parsed - date.today()).days
            items.append(entry)
        return sorted(items, key=lambda entry: str(entry["deadline_date"]))

    def clear_all(self) -> None:
        """Delete all saved data (privacy reset)."""
        with self._session() as conn:
            conn.execute("DELETE FROM letters")
            conn.execute("DELETE FROM documents")

    def delete_document(self, document_id: int) -> None:
        """Delete one document and the letters drafted from it."""
        with self._session() as conn:
            conn.execute("DELETE FROM letters WHERE document_id = ?", (document_id,))
            conn.execute("DELETE FROM documents WHERE id = ?", (document_id,))
