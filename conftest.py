"""Make the project importable and isolate tests from the real environment."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture(autouse=True)
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep tests off the real database, the .env file and the network."""
    monkeypatch.setenv("PAPERSLAYER_DB", str(tmp_path / "paperslayer-test.db"))
    variables = ["PAPERSLAYER_API_KEY", "PAPERSLAYER_MODEL", "OPENAI_API_KEY"]
    for index in range(1, 6):
        variables += [
            f"PAPERSLAYER_FALLBACK_{index}_API_KEY",
            f"PAPERSLAYER_FALLBACK_{index}_BASE_URL",
            f"PAPERSLAYER_FALLBACK_{index}_MODEL",
        ]
    for variable in variables:
        monkeypatch.setenv(variable, "")
