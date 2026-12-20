"""Make the project importable and isolate tests from the real environment."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture(autouse=True)
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep tests off the real database and force the offline brain."""
    monkeypatch.setenv("PAPERSLAYER_DB", str(tmp_path / "paperslayer-test.db"))
    for variable in ("PAPERSLAYER_API_KEY", "PAPERSLAYER_MODEL", "OPENAI_API_KEY"):
        monkeypatch.setenv(variable, "")
