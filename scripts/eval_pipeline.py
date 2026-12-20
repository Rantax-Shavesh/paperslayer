"""Offline evaluation harness for the PaperSlayer agent pipeline.

Each case in ``evals/cases.jsonl`` runs through the full pipeline (explain ->
plan -> draft -> verify) in offline mode, and every expectation is graded by
deterministic code. Exit code 1 if any case fails.

Usage:
    python scripts/eval_pipeline.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import agent
from src.llm import LLMClient, LLMConfig


def _offline_llm() -> LLMClient:
    return LLMClient(LLMConfig(api_key=None, base_url="http://localhost", model=None))


def _load_cases() -> list[dict[str, Any]]:
    path = ROOT / "evals" / "cases.jsonl"
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [json.loads(line) for line in lines]


def run_case(llm: LLMClient, case: dict[str, Any]) -> dict[str, bool]:
    """Run one case through the pipeline and return the per-expectation results."""
    text = (ROOT / case["file"]).read_text(encoding="utf-8")
    analysis = agent.run_analysis(llm, text)
    draft = agent.draft_and_verify(
        llm,
        letter_text=text,
        entities=analysis.entities,
        grounds=analysis.grounds[:2],
        answers=[],
        identity={"name": "A. Student", "address": "", "tone": "Firm but polite"},
    )
    return {
        "doc_type": analysis.entities["doc_type"] == case["doc_type"],
        "reference_id": analysis.entities["reference_id"] == case["reference_id"],
        "amount": analysis.entities["amount"] == case["amount"],
        "deadline_present": bool(analysis.entities["deadline"]) == case["deadline_present"],
        "letter_contains": all(
            token in draft.letter for token in case["must_include_in_letter"]
        ),
        "no_warnings": not draft.warnings,
    }


def main() -> int:
    llm = _offline_llm()
    cases = _load_cases()
    failures = 0
    for case in cases:
        checks = run_case(llm, case)
        status = "PASS" if all(checks.values()) else "FAIL"
        if status == "FAIL":
            failures += 1
        print(f"[{status}] {case['file']}")
        for name, ok in checks.items():
            if not ok:
                print(f"    - {name} failed")
    print(f"\n{len(cases) - failures}/{len(cases)} cases passed")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
