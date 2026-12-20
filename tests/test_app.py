"""Smoke tests: the Streamlit app renders and the main flow runs without exceptions."""

from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

APP = Path(__file__).resolve().parent.parent / "app.py"
SAMPLE = (Path(__file__).resolve().parent.parent / "samples" / "parking_ticket.txt").read_text(
    encoding="utf-8"
)


def _button(app: AppTest, label: str):  # type: ignore[no-untyped-def]
    return next(button for button in app.button if button.label == label)


def test_app_renders_without_exception() -> None:
    app = AppTest.from_file(str(APP), default_timeout=60).run()
    assert not app.exception


def test_app_analyzes_pasted_letter_and_drafts_response() -> None:
    app = AppTest.from_file(str(APP), default_timeout=60).run()
    app.text_area(key="paste_box").input(SAMPLE)
    app.run()  # re-render so the "Run the agent" button enables
    _button(app, "Run the agent").click().run()
    assert not app.exception
    assert app.session_state["entities"] is not None
    assert app.session_state["entities"]["reference_id"] == "RV-48213-B"

    _button(app, "Draft my response").click().run()
    assert not app.exception
    result = app.session_state["draft_result"]
    assert result is not None
    assert "RV-48213-B" in result.letter

    _button(app, "Save draft to tracker").click().run()
    assert not app.exception
