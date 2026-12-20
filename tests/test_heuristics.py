"""Tests for the regex heuristics used by the offline brain."""

from datetime import date
from pathlib import Path

import pytest

from src import mock_brain

SAMPLES = Path(__file__).resolve().parent.parent / "samples"


def test_classifies_parking_ticket() -> None:
    text = (SAMPLES / "parking_ticket.txt").read_text(encoding="utf-8")
    facts = mock_brain.analyze_letter(text)
    assert facts["doc_type"] == "parking_ticket"
    assert facts["amount"] == "$75.00"
    assert facts["deadline"]
    assert facts["reference_id"] == "RV-48213-B"
    assert facts["quotes"]


def test_deadline_prefers_the_earliest_future_date(monkeypatch: pytest.MonkeyPatch) -> None:
    class _FixedDate(date):
        @classmethod
        def today(cls) -> date:
            return date(2026, 12, 20)

    monkeypatch.setattr("src.mock_brain.date", _FixedDate)
    text = (SAMPLES / "parking_ticket.txt").read_text(encoding="utf-8")
    # The contest cutoff (January 2) expires before the payment date (January 11).
    assert mock_brain.analyze_letter(text)["deadline"] == "January 2, 2027"


def test_classifies_insurance_denial() -> None:
    text = (SAMPLES / "insurance_denial.txt").read_text(encoding="utf-8")
    facts = mock_brain.analyze_letter(text)
    assert facts["doc_type"] == "insurance_denial"
    assert facts["reference_id"] == "NH-2026-119873"
    assert facts["deadline"]
    assert facts["amount"] == "$640.00"


@pytest.mark.parametrize(
    ("filename", "doc_type"),
    [
        ("parking_ticket.txt", "parking_ticket"),
        ("insurance_denial.txt", "insurance_denial"),
        ("landlord_notice.txt", "landlord_notice"),
        ("refund_dispute.txt", "refund_dispute"),
    ],
)
def test_every_sample_is_classified(filename: str, doc_type: str) -> None:
    text = (SAMPLES / filename).read_text(encoding="utf-8")
    facts = mock_brain.analyze_letter(text)
    assert facts["doc_type"] == doc_type
    assert facts["deadline"]
    assert facts["summary"]
    assert facts["plain_explanation"]


def test_find_dates_and_amounts_are_ordered() -> None:
    text = "Fine: $40.00 on 12/02/2026. Due 2026-12-30. Late fee $10.00 on January 5, 2027."
    assert mock_brain.find_amounts(text) == ["$40.00", "$10.00"]
    assert mock_brain.find_dates(text) == ["12/02/2026", "2026-12-30", "January 5, 2027"]


def test_grounds_and_questions_exist_for_every_type() -> None:
    for doc_type in ("parking_ticket", "insurance_denial", "landlord_notice", "refund_dispute"):
        assert mock_brain.grounds_for(doc_type)
        assert mock_brain.questions_for(doc_type)
