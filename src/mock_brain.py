"""Deterministic offline brain.

When no LLM is configured (or the endpoint fails), PaperSlayer falls back to
these regex heuristics and templates so the app stays fully usable. The same
helpers are reused for fact-checking LLM output.
"""

from __future__ import annotations

import json
import re
from datetime import date
from typing import Any

from .dates import parse_date

_TASK_RE = re.compile(r"\[TASK:(\w+)\]")

_MONTHS = (
    "January|February|March|April|May|June|July|August|September|October|November|December"
)
_SHORT_MONTHS = "Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec"

DATE_PATTERNS: list[re.Pattern[str]] = [
    re.compile(rf"\b(?:{_MONTHS})\s+\d{{1,2}}(?:st|nd|rd|th)?,\s+\d{{4}}\b"),
    re.compile(rf"\b(?:{_SHORT_MONTHS})\.?\s+\d{{1,2}}(?:st|nd|rd|th)?,\s+\d{{4}}\b"),
    re.compile(rf"\b\d{{1,2}}\s+(?:{_MONTHS})\s+\d{{4}}\b"),
    re.compile(r"\b\d{1,2}/\d{1,2}/\d{2,4}\b"),
    re.compile(r"\b\d{4}-\d{2}-\d{2}\b"),
]

_AMOUNT_RE = re.compile(r"(?:US\$|\$|USD|₹|INR|€)\s?\d[\d,]*(?:\.\d{2})?")
_REFERENCE_RE = re.compile(
    r"(?:Citation|Claim|Reference|Ref|Case|Notice|Ticket|Invoice|Order|Policy)"
    r"\s*(?:No\.?|Number|ID)?\s*[:#]\s*([A-Z0-9][A-Z0-9-]{3,})",
    re.IGNORECASE,
)
_ISSUER_HINTS = (
    "city of",
    "county",
    "department",
    "bureau",
    "authority",
    "insurance",
    "agency",
    "office",
    "company",
    "llc",
    "inc",
    "bank",
)
_DEADLINE_HINT_WEIGHTS = {
    "deadline": 5,
    "due": 5,
    "appeal": 4,
    "contest": 4,
    "respond": 3,
    "within": 2,
    "before": 2,
    "by ": 1,
}

_DOC_TYPE_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("parking_ticket", ("parking", "citation", "violation", "meter", "vehicle", "fine")),
    (
        "insurance_denial",
        ("insurance", "claim", "denial", "not medically necessary", "not covered", "appeal"),
    ),
    ("landlord_notice", ("lease", "landlord", "tenant", "deposit", "rent")),
    ("refund_dispute", ("refund", "order", "subscription", "charge", "invoice", "billing")),
]

_DOC_LABELS = {
    "parking_ticket": "parking ticket",
    "insurance_denial": "insurance claim denial",
    "landlord_notice": "landlord notice",
    "refund_dispute": "refund or billing dispute",
    "generic_letter": "formal notice",
}

_EXPLAIN_TEMPLATES: dict[str, tuple[str, str]] = {
    "parking_ticket": (
        "This is a parking ticket from {issuer} asking for {amount}.",
        (
            "A parking ticket is an accusation, not a final decision: you can usually contest it in "
            "writing before {deadline}. If you ignore it, the fine can grow and may affect your "
            "registration or credit."
        ),
    ),
    "insurance_denial": (
        "This is a claim denial from {issuer} affecting {amount}.",
        (
            "The insurer refused to pay, but a denial is often reversible: you can appeal in writing "
            "before {deadline}, usually with a letter and support from your provider. If you do not "
            "appeal in time, the decision becomes final."
        ),
    ),
    "landlord_notice": (
        "This is a notice from {issuer}.",
        (
            "A landlord notice often carries a hard deadline ({deadline}). You usually have the right "
            "to respond in writing and to dispute charges or deductions, so keep copies of everything."
        ),
    ),
    "refund_dispute": (
        "This is a billing or refund notice from {issuer} involving {amount}.",
        (
            "You can often dispute this in writing before {deadline} and ask for a correction, refund "
            "or chargeback evidence."
        ),
    ),
    "generic_letter": (
        "This is a formal notice from {issuer}.",
        (
            "It likely contains a deadline ({deadline}). Read it carefully and respond in writing "
            "before it passes."
        ),
    ),
}

_GROUNDS: dict[str, list[str]] = {
    "parking_ticket": [
        "The signs or meter rules were unclear or missing at the location",
        "The meter or payment machine was broken",
        "The details on the ticket are incorrect (time, location, plate or code)",
        "I have proof of payment or a valid permit",
        "An emergency forced the stop",
    ],
    "insurance_denial": [
        "The service was medically necessary and supported by my provider",
        "The denial reason is vague or does not match my records",
        "Required pre-authorization was obtained before the service",
        "The claim was filed within the insurer's deadline",
        "The billing code is incorrect and should be corrected",
    ],
    "landlord_notice": [
        "The notice does not match what the lease actually says",
        "The charge or deduction is not itemized or documented",
        "I was never given the required notice period",
        "Normal wear and tear is being treated as damage",
        "I have photos and records from move-in and move-out",
    ],
    "refund_dispute": [
        "The charge is wrong or duplicated",
        "The product or service was not delivered as promised",
        "I canceled in time and was still charged",
        "The seller has not responded to my earlier requests",
    ],
    "generic_letter": [
        "The facts stated in the letter are inaccurate",
        "I never received the original notice",
        "The deadline or process was not clearly explained",
    ],
}

_QUESTIONS: dict[str, list[str]] = {
    "parking_ticket": [
        "Was there clear signage about the parking rule where you parked?",
        "Do you have photos, a receipt or a permit from that day?",
        "What outcome do you want: dismissal, reduced fine, or a hearing?",
    ],
    "insurance_denial": [
        "Did your provider say the service was medically necessary?",
        "Was pre-authorization obtained before the service?",
        "What is the exact denial code on the letter?",
    ],
    "landlord_notice": [
        "What does your lease say about this charge or notice?",
        "Do you have move-in/move-out photos and receipts?",
        "What outcome do you want: withdrawal, itemization, or more time?",
    ],
    "refund_dispute": [
        "What did the seller promise, and what was delivered?",
        "Do you have your order confirmation and cancellation records?",
        "Have you already contacted the seller? What did they say?",
    ],
    "generic_letter": [
        "What outcome do you want from the sender?",
        "Do you have documents that support your version of events?",
    ],
}

_OPENERS = {
    "parking_ticket": (
        "I am writing to formally contest parking citation {reference} (fine amount: {amount})."
    ),
    "insurance_denial": (
        "I am writing to appeal the denial of my insurance claim {reference} "
        "(billed amount: {amount})."
    ),
    "landlord_notice": "I am writing in response to {reference} regarding {amount}.",
    "refund_dispute": "I am writing to dispute a charge of {amount} on {reference}.",
    "generic_letter": "I am writing in response to {reference} ({amount}).",
}

_REQUESTS = {
    "parking_ticket": (
        "I request that this citation be dismissed or, alternatively, that an administrative "
        "hearing be scheduled."
    ),
    "insurance_denial": "I request that you reverse this denial and reprocess the claim for payment.",
    "landlord_notice": "I request a written, itemized response and that the disputed charge be withdrawn.",
    "refund_dispute": "I request a full refund of the disputed amount within 14 business days.",
    "generic_letter": "I request a written response addressing the points above.",
}

_CHECKLISTS: dict[str, list[str]] = {
    "parking_ticket": [
        "Check that the citation number and amount in the letter match your notice exactly.",
        "Attach photos of signage, the meter, or your payment receipt.",
        "Send before the contest deadline and keep a dated copy.",
        "If rejected, ask for an administrative hearing in writing.",
    ],
    "insurance_denial": [
        "Ask your provider for a short letter of medical necessity.",
        "Attach the denial letter and any pre-authorization records.",
        "Submit the appeal before the deadline on the notice.",
        "Keep proof of submission and request a written decision.",
    ],
    "landlord_notice": [
        "Attach your lease, move-in/move-out photos and receipts.",
        "Send by a trackable method and keep a copy.",
        "Check your local rules on deposit return deadlines.",
    ],
    "refund_dispute": [
        "Attach the receipt, order confirmation and your cancellation records.",
        "Reference the order number exactly as printed.",
        "If ignored, escalate with a chargeback or consumer complaint.",
    ],
    "generic_letter": [
        "Re-check every date and amount against the original letter.",
        "Attach copies of any evidence you mention.",
        "Send before the deadline and keep a dated copy.",
    ],
}


def _section(text: str, name: str) -> str:
    match = re.search(rf"<<{name}>>\n(.*?)\n<<END:{name}>>", text, re.DOTALL)
    return match.group(1).strip() if match else ""


def _first_json(text: str) -> dict[str, Any]:
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        return {}
    try:
        data = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def _find_all(haystack: str, needle: str) -> list[int]:
    positions: list[int] = []
    start = 0
    while True:
        index = haystack.find(needle, start)
        if index == -1:
            return positions
        positions.append(index)
        start = index + 1


def find_amounts(text: str) -> list[str]:
    """Return every money amount in the text, as written."""
    return [match.group(0).strip() for match in _AMOUNT_RE.finditer(text)]


def find_dates(text: str) -> list[str]:
    """Return every recognizable date in the text, in reading order."""
    found: list[tuple[int, str]] = []
    for pattern in DATE_PATTERNS:
        found.extend((match.start(), match.group(0)) for match in pattern.finditer(text))
    return [value for _, value in sorted(found)]


def classify(text: str) -> str:
    """Guess the document type from keywords."""
    lowered = text.lower()
    best, best_score = "generic_letter", 0
    for doc_type, keywords in _DOC_TYPE_RULES:
        score = sum(1 for keyword in keywords if keyword in lowered)
        if score > best_score:
            best, best_score = doc_type, score
    return best


def _issuer(text: str) -> str:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    for line in lines[:8]:
        lowered = line.lower()
        if any(hint in lowered for hint in _ISSUER_HINTS):
            return line[:80]
    return lines[0][:80] if lines else ""


def _reference(text: str) -> str:
    candidates = [
        match.group(1).strip().rstrip(".,;:")
        for match in _REFERENCE_RE.finditer(text)
        if match.group(1).strip()
    ]
    if not candidates:
        return ""
    for candidate in candidates:
        if any(char.isdigit() for char in candidate):
            return candidate
    return candidates[0]


def _deadline(text: str) -> str:
    dates = [(match.start(), match.group(0)) for pattern in DATE_PATTERNS for match in pattern.finditer(text)]
    if not dates:
        return ""
    dates.sort()
    today = date.today()
    future = [
        (parsed, value)
        for _, value in dates
        if (parsed := parse_date(value)) is not None and parsed >= today
    ]
    if future:
        # The earliest actionable date is the one that actually expires first.
        return min(future)[1]
    lowered = text.lower()
    hint_positions = [
        (position, weight)
        for hint, weight in _DEADLINE_HINT_WEIGHTS.items()
        for position in _find_all(lowered, hint)
    ]
    if not hint_positions:
        return dates[0][1]
    _, value = min(
        dates,
        key=lambda item: min(
            abs(item[0] - position) / weight for position, weight in hint_positions
        ),
    )
    return value


def _quotes(text: str) -> list[str]:
    sentences = re.split(r"(?<=[.!?])\s+", " ".join(text.split()))
    priority = [
        sentence
        for sentence in sentences
        if any(token in sentence for token in ("$", "₹", "€", "due", "deadline", "within", "before"))
    ]
    chosen = (priority or sentences)[:2]
    return [sentence[:240] for sentence in chosen if sentence.strip()]


def _explain(doc_type: str, issuer: str, amount: str, deadline: str) -> tuple[str, str]:
    summary_template, explain_template = _EXPLAIN_TEMPLATES.get(
        doc_type, _EXPLAIN_TEMPLATES["generic_letter"]
    )
    values = {
        "issuer": issuer or "the sender",
        "amount": amount or "an unspecified amount",
        "deadline": deadline or "the stated deadline",
    }
    return summary_template.format(**values), explain_template.format(**values)


def analyze_letter(text: str) -> dict[str, Any]:
    """Extract structured facts from a letter with regex heuristics."""
    doc_type = classify(text)
    issuer = _issuer(text)
    reference = _reference(text)
    amounts = find_amounts(text)
    amount = amounts[0] if amounts else ""
    deadline = _deadline(text)
    summary, explanation = _explain(doc_type, issuer, amount, deadline)

    key_facts: list[str] = []
    if reference:
        key_facts.append(f"Reference: {reference}")
    if amount:
        key_facts.append(f"Amount at stake: {amount}")
    if deadline:
        key_facts.append(f"Key deadline: {deadline}")
    key_facts.append(f"Document type: {_DOC_LABELS.get(doc_type, doc_type)}")

    return {
        "doc_type": doc_type,
        "issuer": issuer,
        "reference_id": reference,
        "amount": amount,
        "deadline": deadline,
        "summary": summary,
        "plain_explanation": explanation,
        "key_facts": key_facts[:6],
        "quotes": _quotes(text),
    }


def grounds_for(doc_type: str) -> list[str]:
    """Plausible pushback reasons for a document type."""
    return list(_GROUNDS.get(doc_type, _GROUNDS["generic_letter"]))


def questions_for(doc_type: str) -> list[str]:
    """Clarifying questions for a document type."""
    return list(_QUESTIONS.get(doc_type, _QUESTIONS["generic_letter"]))


def _search_value(block: str, key: str) -> str:
    match = re.search(rf"^{key}:\s*(.+)$", block, re.MULTILINE)
    return match.group(1).strip() if match else ""


def _parse_answers(block: str) -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []
    for chunk in re.split(r"(?m)^Q: ", block)[1:]:
        question, _, answer = chunk.partition("\nA: ")
        pairs.append((question.strip(), answer.strip()))
    return pairs


def _draft_letter(user: str) -> str:
    facts = _first_json(_section(user, "FACTS"))
    grounds = [
        line.strip("-• ").strip()
        for line in _section(user, "GROUNDS").splitlines()
        if line.strip()
    ]
    identity_block = _section(user, "IDENTITY")
    name = _search_value(identity_block, "Name")
    address = _search_value(identity_block, "Address")
    name = "" if name in {"", "(not provided)"} else name
    address = "" if address in {"", "(not provided)"} else address
    answers = _parse_answers(_section(user, "ANSWERS"))

    doc_type = str(facts.get("doc_type") or "generic_letter")
    issuer = str(facts.get("issuer") or "the recipient organization")
    reference = str(facts.get("reference_id") or "")
    amount = str(facts.get("amount") or "")
    deadline = str(facts.get("deadline") or "")

    lines: list[str] = [date.today().strftime("%B %d, %Y"), "", issuer, "", "Dear Sir or Madam,", ""]

    reference_bits = []
    if reference:
        reference_bits.append(f"Reference: {reference}.")
    if amount:
        reference_bits.append(f"Amount at issue: {amount}.")
    if reference_bits:
        lines.extend([" ".join(reference_bits), ""])

    opener = _OPENERS.get(doc_type, _OPENERS["generic_letter"]).format(
        reference=reference or "the notice",
        amount=amount or "the amount stated",
    )
    lines.extend([opener, ""])

    if grounds:
        lines.append("I am contesting this on the following grounds:")
        for index, ground in enumerate(grounds, 1):
            lines.append(f"{index}. {ground}.")
        lines.append("")

    filled_answers = [(q, a) for q, a in answers if a]
    if filled_answers:
        lines.append("Additional context:")
        for question, answer in filled_answers:
            lines.append(f"- {question} {answer}")
        lines.append("")

    if deadline:
        lines.extend(
            [
                f"I am sending this before the deadline stated on the notice ({deadline}).",
                "",
            ]
        )

    lines.extend(
        [
            _REQUESTS.get(doc_type, _REQUESTS["generic_letter"]),
            "",
            "Please confirm receipt of this letter in writing.",
            "",
            "Sincerely,",
            name,
            address,
        ]
    )
    return "\n".join(lines).strip() + "\n"


def _verify(user: str) -> dict[str, Any]:
    facts = _first_json(_section(user, "FACTS"))
    doc_type = str(facts.get("doc_type") or "generic_letter")
    checklist = _CHECKLISTS.get(doc_type, _CHECKLISTS["generic_letter"])
    return {"checklist": list(checklist), "warnings": []}


def respond(system: str, user: str, *, json_mode: bool = False) -> str:
    """Produce a deterministic reply for a prompt in offline mode."""
    match = _TASK_RE.search(system)
    task = match.group(1) if match else "chat"
    if task == "extract":
        letter = _section(user, "LETTER") or user
        return json.dumps(analyze_letter(letter), indent=2)
    if task == "grounds":
        facts = _first_json(_section(user, "FACTS"))
        doc_type = str(facts.get("doc_type") or "generic_letter")
        return json.dumps(
            {"grounds": grounds_for(doc_type), "questions": questions_for(doc_type)}, indent=2
        )
    if task == "letter":
        return _draft_letter(user)
    if task == "verify":
        return json.dumps(_verify(user), indent=2)
    return "Offline demo mode: no model is configured."
