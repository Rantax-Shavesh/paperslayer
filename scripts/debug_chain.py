"""Debug helper: show the endpoint chain and each endpoint's raw result."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.llm import LLMClient


def main() -> int:
    client = LLMClient()
    for endpoint in client.all_configs:
        for json_mode in (False, True):
            label = "json" if json_mode else "text"
            print(f"--- {endpoint.model} [{label}]")
            try:
                reply = client._chat_with(
                    endpoint, "You are a test.", "Reply with exactly: OK", json_mode=json_mode
                )
                print("ok:", reply[:120].replace("\n", " "))
            except Exception as exc:  # noqa: BLE001 - debug script
                print("fail:", type(exc).__name__, str(exc)[:300])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
