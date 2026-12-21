"""Build captions (SRT) for the PaperSlayer demo video from the scene narration.

Timings are derived from the rendered segment durations, so the captions always
match the final cut.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

DIR = Path(__file__).resolve().parent

SCENES = [
    ("seg_01.mp4", "This is a parking ticket. Seventy-five dollars, a deadline buried in paragraph three, and nobody to call. Miss it, and it gets worse."),
    ("seg_02.mp4", "PaperSlayer reads it for you. One upload, and the agent pulls out the issuer, the amount, the real deadline, and explains it in plain English."),
    ("seg_03.mp4", "Then it plans your pushback. Pick your grounds, answer two questions, and it drafts the response letter - using only facts from your letter. No invented numbers."),
    ("seg_04.mp4", "Before you send it, a fact-check pass compares every amount and date in the draft against the original. Then the deadline lands in your tracker."),
    ("seg_05.mp4", "Under the hood: a four-step agent pipeline - read, plan, draft, verify - over any OpenAI-compatible model, with a deterministic offline fallback. The demo never dies."),
    ("seg_06.mp4", "PaperSlayer. Slay your paperwork. Live now, at paperslayer dot streamlit dot app."),
]

MAX_WORDS = 8


def duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(out.stdout.strip())


def chunks(text: str) -> list[str]:
    words = text.split()
    return [" ".join(words[i : i + MAX_WORDS]) for i in range(0, len(words), MAX_WORDS)]


def stamp(seconds: float) -> str:
    millis = int(round(seconds * 1000))
    hours, rest = divmod(millis, 3_600_000)
    minutes, rest = divmod(rest, 60_000)
    secs, ms = divmod(rest, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def main() -> None:
    entries: list[str] = []
    start = 0.0
    index = 0
    for filename, text in SCENES:
        scene_len = duration(DIR / filename)
        parts = chunks(text)
        weights = [len(part) for part in parts]
        total = sum(weights) or 1
        cursor = start + 0.25
        usable = max(scene_len - 0.5, 0.5)
        for part, weight in zip(parts, weights):
            span = usable * weight / total
            index += 1
            entries.append(
                f"{index}\n{stamp(cursor)} --> {stamp(cursor + span - 0.05)}\n{part}\n"
            )
            cursor += span
        start += scene_len
    out = DIR / "demo.srt"
    out.write_text("\n".join(entries), encoding="utf-8")
    print(f"wrote {out} ({index} captions, {start:.1f}s total)")


if __name__ == "__main__":
    main()
