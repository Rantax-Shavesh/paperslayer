"""The PaperSlayer agent pipeline: read -> plan -> draft -> verify."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from . import mock_brain, prompts
from .dates import parse_date
from .llm import LLMClient, LLMError, extract_json

_VALID_DOC_TYPES = {
    "parking_ticket",
    "insurance_denial",
    "landlord_notice",
    "refund_dispute",
    "generic_letter",
}

MAX_LETTER_CHARS = 20_000

_ENTITY_DEFAULTS: dict[str, Any] = {
    "doc_type": "generic_letter",
    "issuer": "",
    "reference_id": "",
    "amount": "",
    "deadline": "",
    "summary": "",
    "plain_explanation": "",
    "key_facts": [],
    "quotes": [],
}


@dataclass
class TraceEvent:
    """One visible step of an agent run."""

    step: int
    name: str
    status: str  # "ok" | "fallback" | "error"
    detail: str


@dataclass
class AnalysisResult:
    """Output of the explain + plan phase."""

    entities: dict[str, Any]
    grounds: list[str]
    questions: list[str]
    trace: list[TraceEvent] = field(default_factory=list)


@dataclass
class DraftResult:
    """Output of the draft + verify phase."""

    letter: str
    checklist: list[str]
    warnings: list[str]
    fact_warnings: list[str] = field(default_factory=list)
    trace: list[TraceEvent] = field(default_factory=list)


def _clip(text: str) -> tuple[str, bool]:
    """Cap the letter length so a giant PDF cannot blow up the context window."""
    if len(text) <= MAX_LETTER_CHARS:
        return text, False
    return text[:MAX_LETTER_CHARS] + "\n[The letter was truncated for length.]", True


def normalize_entities(raw: dict[str, Any]) -> dict[str, Any]:
    """Coerce a model (or hostile) JSON reply into the shape the app expects."""
    entities: dict[str, Any] = {}
    for key, default in _ENTITY_DEFAULTS.items():
        value = raw.get(key, default)
        if isinstance(default, list):
            entities[key] = [str(item) for item in value][:6] if isinstance(value, list) else []
        else:
            entities[key] = " ".join(str(value or "").split())[:400]
    if entities["doc_type"] not in _VALID_DOC_TYPES:
        entities["doc_type"] = "generic_letter"
    return entities


def _norm_amount(raw: str) -> str:
    digits = re.sub(r"[^\d.,]", "", raw)
    if not digits:
        return ""
    if "," in digits and "." in digits:
        if digits.rfind(",") > digits.rfind("."):
            digits = digits.replace(".", "").replace(",", ".")
        else:
            digits = digits.replace(",", "")
    elif "," in digits:
        head, _, tail = digits.rpartition(",")
        digits = f"{head}.{tail}" if len(tail) == 2 else digits.replace(",", "")
    try:
        return f"{float(digits):.2f}"
    except ValueError:
        return digits


def _norm_date(raw: str) -> str:
    return " ".join(raw.lower().split())


_PLACEHOLDER_RE = re.compile(r"\[[^\]\n]{2,60}\]")


def fact_check(draft: str, source: str, reference_id: str = "") -> list[str]:
    """Flag amounts or dates in the draft that do not appear in the original letter.

    Also flags a missing reference number and leftover bracketed placeholders.
    The draft's own dateline (today's date) is allowed.
    """
    warnings: list[str] = []
    source_amounts = {_norm_amount(amount) for amount in mock_brain.find_amounts(source)}
    for amount in mock_brain.find_amounts(draft):
        if _norm_amount(amount) not in source_amounts:
            warnings.append(
                f"Amount '{amount}' in the draft does not appear in the original letter - double-check it."
            )
    source_dates = {_norm_date(value) for value in mock_brain.find_dates(source)}
    source_dates.add(_norm_date(date.today().strftime("%B %d, %Y")))
    source_parsed = {
        parsed for value in source_dates if (parsed := parse_date(value)) is not None
    }
    source_parsed.add(date.today())
    for value in mock_brain.find_dates(draft):
        if _norm_date(value) in source_dates:
            continue
        parsed = parse_date(value)
        if parsed is not None and parsed in source_parsed:
            continue
        warnings.append(
            f"Date '{value}' in the draft does not appear in the original letter - double-check it."
        )
    if reference_id and reference_id not in draft:
        warnings.append(f"The draft is missing the reference number {reference_id}.")
    for placeholder in _PLACEHOLDER_RE.findall(draft):
        warnings.append(f"Replace the placeholder {placeholder} before sending.")
    return warnings


def _extract_step(llm: LLMClient, letter_text: str) -> tuple[dict[str, Any], TraceEvent]:
    try:
        raw = llm.chat(prompts.EXTRACT_SYSTEM, prompts.extract_user(letter_text), json_mode=True)
        entities = normalize_entities(extract_json(raw))
        label = entities["doc_type"].replace("_", " ")
        detail = f"Identified a {label} from {entities['issuer'] or 'the sender'}."
        return entities, TraceEvent(1, "Read the letter", "ok", detail)
    except (LLMError, ValueError, TypeError, KeyError) as exc:
        entities = normalize_entities(mock_brain.analyze_letter(letter_text))
        detail = f"Model output unusable ({exc.__class__.__name__}); used offline heuristics."
        return entities, TraceEvent(1, "Read the letter", "fallback", detail)


def _plan_step(
    llm: LLMClient, entities: dict[str, Any], letter_text: str
) -> tuple[list[str], list[str], TraceEvent]:
    try:
        raw = llm.chat(
            prompts.GROUNDS_SYSTEM, prompts.grounds_user(entities, letter_text), json_mode=True
        )
        data = extract_json(raw)
        raw_grounds = data.get("grounds")
        raw_questions = data.get("questions")
        grounds = (
            [str(item).strip() for item in raw_grounds if str(item).strip()]
            if isinstance(raw_grounds, list)
            else []
        )
        questions = (
            [str(item).strip() for item in raw_questions if str(item).strip()]
            if isinstance(raw_questions, list)
            else []
        )
        grounds = list(dict.fromkeys(grounds))[:6]
        questions = list(dict.fromkeys(questions))[:4]
        if not grounds:
            raise ValueError("No grounds returned")
        detail = f"Proposed {len(grounds)} grounds and {len(questions)} clarifying questions."
        return grounds, questions, TraceEvent(2, "Plan the pushback", "ok", detail)
    except (LLMError, ValueError, TypeError, KeyError):
        doc_type = str(entities.get("doc_type") or "generic_letter")
        grounds = mock_brain.grounds_for(doc_type)
        questions = mock_brain.questions_for(doc_type)
        detail = "Used the built-in playbook for this document type."
        return grounds, questions, TraceEvent(2, "Plan the pushback", "fallback", detail)


def run_analysis(llm: LLMClient, letter_text: str) -> AnalysisResult:
    """Explain a letter and plan a pushback."""
    letter_text, truncated = _clip(letter_text)
    entities, first = _extract_step(llm, letter_text)
    if truncated:
        first.detail += f" (input truncated to {MAX_LETTER_CHARS} characters)"
    grounds, questions, second = _plan_step(llm, entities, letter_text)
    return AnalysisResult(
        entities=entities, grounds=grounds, questions=questions, trace=[first, second]
    )


def _verify_step(
    llm: LLMClient,
    letter: str,
    entities: dict[str, Any],
    letter_text: str,
) -> tuple[list[str], list[str], str]:
    user_prompt = prompts.verify_user(letter, entities, letter_text)
    try:
        raw = llm.chat(prompts.VERIFY_SYSTEM, user_prompt, json_mode=True)
        data = extract_json(raw)
        raw_checklist = data.get("checklist")
        raw_warnings = data.get("warnings")
        checklist = (
            [str(item) for item in raw_checklist if str(item).strip()]
            if isinstance(raw_checklist, list)
            else []
        )
        warnings = (
            [str(item) for item in raw_warnings if str(item).strip()]
            if isinstance(raw_warnings, list)
            else []
        )
        if not checklist:
            raise ValueError("No checklist returned")
        return checklist, warnings, "ok"
    except (LLMError, ValueError, TypeError, KeyError):
        try:
            fallback = json.loads(
                mock_brain.respond(prompts.VERIFY_SYSTEM, user_prompt, json_mode=True)
            )
            checklist = [str(item) for item in fallback.get("checklist", [])]
            warnings = [str(item) for item in fallback.get("warnings", [])]
        except (ValueError, TypeError):
            checklist, warnings = [], []
        if not checklist:
            checklist = ["Re-check every date and amount against the original letter."]
        return checklist, warnings, "fallback"


def draft_and_verify(
    llm: LLMClient,
    *,
    letter_text: str,
    entities: dict[str, Any],
    grounds: list[str],
    answers: list[tuple[str, str]],
    identity: dict[str, str],
) -> DraftResult:
    """Draft a response letter and fact-check it against the original."""
    letter_text, _ = _clip(letter_text)
    trace: list[TraceEvent] = []
    user_prompt = prompts.letter_user(
        facts=entities,
        grounds=grounds,
        answers=answers,
        identity=identity,
        letter_text=letter_text,
    )
    draft_model = getattr(getattr(llm, "config", None), "draft_model", None)
    with_model = getattr(llm, "with_model", None)
    draft_llm = with_model(draft_model) if draft_model and with_model else llm
    try:
        letter = draft_llm.chat(prompts.LETTER_SYSTEM, user_prompt).strip()
        if not letter:
            raise ValueError("Empty letter")
        detail = f"Drafted a {len(letter.split())}-word letter."
        trace.append(TraceEvent(3, "Draft the response", "ok", detail))
    except (LLMError, ValueError, TypeError, KeyError) as exc:
        letter = mock_brain.respond(prompts.LETTER_SYSTEM, user_prompt).strip()
        detail = f"Model call failed ({exc.__class__.__name__}: {str(exc)[:120]}); used the built-in letter template."
        trace.append(TraceEvent(3, "Draft the response", "fallback", detail))

    checklist, warnings, status = _verify_step(llm, letter, entities, letter_text)
    fact_warnings = list(
        dict.fromkeys(
            fact_check(letter, letter_text, str(entities.get("reference_id") or ""))
        )
    )
    warnings = list(dict.fromkeys([*warnings, *fact_warnings]))
    detail = f"{len(checklist)} checklist items, {len(warnings)} warnings."
    trace.append(TraceEvent(4, "Fact-check the draft", status, detail))

    return DraftResult(
        letter=letter,
        checklist=checklist,
        warnings=warnings,
        fact_warnings=fact_warnings,
        trace=trace,
    )
