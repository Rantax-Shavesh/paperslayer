"""End-to-end tests of the agent pipeline in offline mode."""

from pathlib import Path

from src import agent
from src.llm import LLMClient, LLMConfig

SAMPLES = Path(__file__).resolve().parent.parent / "samples"


def _offline_llm() -> LLMClient:
    return LLMClient(LLMConfig(api_key=None, base_url="http://localhost", model=None))


def test_full_pipeline_offline() -> None:
    text = (SAMPLES / "parking_ticket.txt").read_text(encoding="utf-8")
    llm = _offline_llm()

    analysis = agent.run_analysis(llm, text)
    assert analysis.entities["doc_type"] == "parking_ticket"
    assert analysis.entities["reference_id"] == "RV-48213-B"
    assert analysis.grounds
    assert analysis.questions
    assert [event.step for event in analysis.trace] == [1, 2]
    assert all(event.status == "ok" for event in analysis.trace)

    draft = agent.draft_and_verify(
        llm,
        letter_text=text,
        entities=analysis.entities,
        grounds=analysis.grounds[:2],
        answers=[(analysis.questions[0], "There was no signage.")],
        identity={"name": "A. Student", "address": "1 Campus Way", "tone": "Firm but polite"},
    )
    assert "RV-48213-B" in draft.letter
    assert "$75.00" in draft.letter
    assert draft.checklist
    assert draft.warnings == []
    assert [event.step for event in draft.trace] == [3, 4]


def test_fact_check_flags_invented_values() -> None:
    source = "Fine Amount: $75.00. Payment Due By: January 11, 2027."
    draft = "Please reply by March 3, 2031 about the $999.00 charge."
    warnings = agent.fact_check(draft, source)
    assert any("March 3, 2031" in warning for warning in warnings)
    assert any("$999.00" in warning for warning in warnings)


def test_fact_check_allows_matching_values() -> None:
    source = "Fine Amount: $75.00. Payment Due By: January 11, 2027."
    draft = "I contest the $75 ticket and am writing before January 11, 2027."
    assert agent.fact_check(draft, source) == []


def test_normalize_entities_is_defensive() -> None:
    entities = agent.normalize_entities({"doc_type": "alien_invasion", "key_facts": "oops"})
    assert entities["doc_type"] == "generic_letter"
    assert entities["key_facts"] == []
    assert entities["issuer"] == ""
