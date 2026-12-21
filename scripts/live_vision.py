"""Smoke-test image transcription against a live multimodal model."""

from __future__ import annotations

import base64
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.llm import LLMClient
from src.prompts import VISION_SYSTEM


def main() -> int:
    llm = LLMClient()
    if not llm.config.live:
        print("no live model configured")
        return 1
    image = ROOT / "docs" / "video" / "slides" / "01_letter.png"
    reply = llm.chat_with_image(
        VISION_SYSTEM,
        "Transcribe this letter exactly as written.",
        base64.b64encode(image.read_bytes()).decode("ascii"),
        "image/png",
    )
    print(reply[:800])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
