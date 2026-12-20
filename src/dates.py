"""Best-effort date parsing shared by the deadline tracker and the heuristics."""

from __future__ import annotations

import re
from datetime import date, datetime

DATE_FORMATS = (
    "%B %d, %Y",
    "%b %d, %Y",
    "%d %B %Y",
    "%d %b %Y",
    "%m/%d/%Y",
    "%Y-%m-%d",
    "%d/%m/%Y",
)


def parse_date(text: str) -> date | None:
    """Parse a date string written in one of the supported formats.

    Args:
        text: A date as written in a letter, e.g. "January 11th, 2027" or "Jan. 11, 2027".

    Returns:
        The parsed date, or None when it cannot be understood.
    """
    cleaned = text.strip()
    cleaned = re.sub(r"(?<=\d)(st|nd|rd|th)\b", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\bSept(?!ember)\.?", "Sep", cleaned)
    cleaned = re.sub(r"\b(Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\.", r"\1", cleaned)
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(cleaned, fmt).date()
        except ValueError:
            continue
    return None
