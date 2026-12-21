"""Smoke-test the live LLM path against a real endpoint (reads .env / env vars)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from src import agent
from src.llm import LLMClient, load_config


def main() -> int:
    config = load_config()
    print("mode:", "live" if config.live else "offline", "| model:", config.model)
    if not config.live:
        return 1

    llm = LLMClient(config)
    text = (ROOT / "samples" / "parking_ticket.txt").read_text(encoding="utf-8")

    analysis = agent.run_analysis(llm, text)
    print("doc_type:", analysis.entities["doc_type"])
    print("reference:", analysis.entities["reference_id"])
    print("amount:", analysis.entities["amount"])
    print("deadline:", analysis.entities["deadline"])
    print("grounds:", len(analysis.grounds), "| questions:", len(analysis.questions))
    for event in analysis.trace:
        print(f"  [{event.status}] step {event.step}: {event.name} - {event.detail}")

    first_question = analysis.questions[0] if analysis.questions else ""
    draft = agent.draft_and_verify(
        llm,
        letter_text=text,
        entities=analysis.entities,
        grounds=analysis.grounds[:2],
        answers=[(first_question, "There was no signage at the spot.")],
        identity={"name": "A. Student", "address": "1 Campus Way", "tone": "Firm but polite"},
    )
    print("letter words:", len(draft.letter.split()))
    print("warnings:", draft.warnings)
    for event in draft.trace:
        print(f"  [{event.status}] step {event.step}: {event.name} - {event.detail}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
