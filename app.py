"""PaperSlayer - Streamlit app.

Upload a bureaucratic letter, get a plain-English explanation, plan a pushback,
draft a response and track the deadline.
"""

from __future__ import annotations

import base64
import html
import json
import os
from datetime import date
from pathlib import Path

import streamlit as st

try:  # Streamlit moved this module between versions
    from streamlit.runtime.scriptrunner import get_script_run_ctx
except ImportError:  # pragma: no cover - depends on the Streamlit version
    from streamlit.runtime.scriptrunner_utils.script_run_context import (
        get_script_run_ctx,
    )

from src import agent
from src.ingest import IngestError, extract_text
from src.llm import LLMClient, LLMError
from src.prompts import VISION_SYSTEM
from src.store import Store, parse_deadline

st.set_page_config(
    page_title="PaperSlayer",
    page_icon="🗡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

_CSS = """
<style>
#MainMenu, footer {visibility: hidden;}
[data-testid="stAppDeployButton"] {display: none;}
[data-testid="stMainMenu"] {display: none;}
.block-container {padding-top: 1.2rem; max-width: 1150px;}
h1, h2, h3 {font-family: Georgia, 'Iowan Old Style', 'Times New Roman', serif; letter-spacing: -0.01em;}
[data-testid="stMetricValue"] {font-size: 1.1rem; font-family: Georgia, serif;}
[data-testid="stSidebar"] {min-width: 310px; border-right: 1px solid rgba(27, 27, 22, 0.12);}
.stTabs [data-baseweb="tab-highlight"] {background-color: #B3261E;}
[data-testid="stExpander"] summary {font-weight: 600;}
</style>
"""

_DOC_LABELS = {
    "parking_ticket": "Parking ticket",
    "insurance_denial": "Insurance denial",
    "landlord_notice": "Landlord notice",
    "refund_dispute": "Refund dispute",
    "generic_letter": "Formal letter",
}

_SAMPLES_DIR = Path(__file__).resolve().parent / "samples"


def _escape(value: object) -> str:
    """Escape untrusted text before rendering it as markdown/HTML."""
    text = html.escape(str(value), quote=False)
    text = text.replace("http://", "hxxp://").replace("https://", "hxxps://")
    for char in ("\\", "[", "]", "`", "*", "_"):
        text = text.replace(char, f"\\{char}")
    return text


def _sample_letters() -> dict[str, str]:
    """Sample letters bundled with the app, keyed by a friendly name."""
    if not _SAMPLES_DIR.is_dir():
        return {}
    return {
        path.stem.replace("_", " ").title(): path.read_text(encoding="utf-8")
        for path in sorted(_SAMPLES_DIR.glob("*.txt"))
    }


@st.cache_resource
def get_llm() -> LLMClient:
    return LLMClient()


def get_store() -> Store:
    """A per-browser-session store, so visitors never see each other's data."""
    if os.getenv("PAPERSLAYER_DB"):
        return Store()
    ctx = get_script_run_ctx()
    session_id = getattr(ctx, "session_id", None) if ctx is not None else None
    if session_id:
        safe_id = "".join(char for char in session_id if char.isalnum() or char in "-_")
        return Store(Path("data") / f"session_{safe_id}.db")
    return Store()


def _doc_label(doc_type: str) -> str:
    return _DOC_LABELS.get(doc_type, doc_type.replace("_", " ").title())


_SAMPLE_PLACEHOLDER = "Choose a sample…"

_IMAGE_TYPES = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg"}

_MAX_RUNS_PER_SESSION = 25

_STATUS_LABELS = {"ok": "Passed", "fallback": "Fallback", "error": "Error"}


def _status_icon(status: str) -> str:
    return {"ok": "✅", "fallback": "🟡", "error": "🔴"}.get(status, "•")


def _render_trace(trace: list[agent.TraceEvent]) -> None:
    with st.expander("How this was worked out"):
        for event in trace:
            label = _STATUS_LABELS.get(event.status, "Step")
            st.markdown(
                f"{_status_icon(event.status)} {label} · **Step {event.step} · {_escape(event.name)}**  \n"
                f"{_escape(event.detail)}"
            )


def _render_entities(entities: dict) -> None:
    cols = st.columns(4)
    cols[0].metric("Document", _doc_label(entities["doc_type"]))
    cols[1].metric("Issuer", entities["issuer"] or "Unknown", help=entities["issuer"] or None)
    cols[2].metric("Amount", entities["amount"] or "-")
    cols[3].metric("Deadline", entities["deadline"] or "-")
    parsed = parse_deadline(entities["deadline"])
    if parsed is not None:
        days = (parsed - date.today()).days
        st.caption(f"⏳ {days} days left" if days >= 0 else f"⏳ {abs(days)} days overdue")
    st.subheader(_escape(entities["summary"] or "Letter analyzed"))
    st.write(_escape(entities["plain_explanation"]))
    if entities["key_facts"]:
        st.markdown("**Key facts**")
        for fact in entities["key_facts"]:
            st.markdown(f"- {_escape(fact)}")
    if entities["quotes"]:
        st.markdown("**From your letter**")
        for quote in entities["quotes"]:
            st.caption(f"“{_escape(quote)}”")


def _init_state() -> None:
    defaults: dict[str, object] = {
        "letter_text": "",
        "entities": None,
        "grounds": [],
        "questions": [],
        "analysis_trace": [],
        "document_id": None,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def _reset_downstream_state() -> None:
    prefixes = ("answer_", "check_", "grounds_select", "letter_editor", "draft_")
    for key in list(st.session_state.keys()):
        if isinstance(key, str) and key.startswith(prefixes):
            del st.session_state[key]


def _tab_explain(llm: LLMClient, store: Store) -> None:
    st.subheader("Drop the letter on me")
    col_upload, col_paste = st.columns(2)
    with col_upload:
        uploaded = st.file_uploader(
            "Upload a letter (PDF, TXT, MD, PNG, JPG)", type=["pdf", "txt", "md", "png", "jpg", "jpeg"]
        )
    with col_paste:
        pasted = st.text_area("…or paste the text", height=180, key="paste_box")

    samples = _sample_letters()
    sample_choice = st.selectbox("…or try a sample letter", [_SAMPLE_PLACEHOLDER, *samples])

    letter_text = ""
    source_label = ""
    if pasted.strip():
        letter_text = pasted.strip()
        source_label = "pasted text"
        if uploaded is not None:
            st.caption("Using the pasted text (it overrides the uploaded file).")
    elif uploaded is not None:
        suffix = uploaded.name.rsplit(".", 1)[-1].lower()
        if suffix in _IMAGE_TYPES:
            if llm.config.live:
                with st.spinner("Reading the letter image…"):
                    try:
                        letter_text = llm.chat_with_image(
                            VISION_SYSTEM,
                            "Transcribe this letter exactly as written. Keep every number, date, reference ID and code.",
                            base64.b64encode(uploaded.getvalue()).decode("ascii"),
                            _IMAGE_TYPES[suffix],
                        )
                        source_label = uploaded.name
                    except LLMError as exc:
                        st.error(str(exc))
            else:
                st.info("Image reading needs a live model - paste the text instead.")
        else:
            try:
                letter_text = extract_text(uploaded.name, uploaded.getvalue())
                source_label = uploaded.name
            except IngestError as exc:
                st.error(str(exc))
    elif sample_choice != _SAMPLE_PLACEHOLDER:
        letter_text = samples[sample_choice]
        source_label = f"sample: {sample_choice}"

    if letter_text.strip():
        st.caption(f"Using: {_escape(source_label)}")

    if len(letter_text) > agent.MAX_LETTER_CHARS:
        st.warning(
            f"This letter is very long; only the first {agent.MAX_LETTER_CHARS:,} "
            "characters are analyzed."
        )

    runs = int(st.session_state.get("analysis_runs", 0))
    limit_reached = runs >= _MAX_RUNS_PER_SESSION
    if st.button(
        "Explain this letter",
        type="primary",
        disabled=not letter_text.strip() or limit_reached,
    ):
        st.session_state.analysis_runs = runs + 1
        try:
            with st.spinner("Reading the letter…"):
                result = agent.run_analysis(llm, letter_text)
        except Exception as exc:  # noqa: BLE001 - last-resort guard so the UI never crashes
            st.error(f"Something went wrong while reading the letter: {exc}")
            return
        _reset_downstream_state()
        st.session_state.letter_text = letter_text
        st.session_state.entities = result.entities
        st.session_state.grounds = result.grounds
        st.session_state.questions = result.questions
        st.session_state.analysis_trace = result.trace
        st.session_state.document_id = store.save_document(
            filename=source_label or "unknown",
            entities=result.entities,
        )
        st.success("Letter analyzed and saved to your tracker.")
        st.caption("Next: open the '2 · Fight back' tab to draft your response.")
    elif limit_reached:
        st.caption("Session limit reached. Reload the page to start fresh.")
    else:
        st.caption("Upload, paste or pick a sample to continue.")

    if st.session_state.entities:
        st.divider()
        _render_entities(st.session_state.entities)
        _render_trace(st.session_state.analysis_trace)


def _tab_fight(llm: LLMClient, store: Store) -> None:
    entities = st.session_state.entities
    if not entities:
        st.info("Run step 1 first: upload a letter in the 'Explain my letter' tab.")
        return

    st.subheader("Plan your pushback")
    selected = st.multiselect(
        "Why are you contesting?",
        options=st.session_state.grounds,
        default=st.session_state.grounds[:2],
        key="grounds_select",
    )

    st.markdown("**A few questions**")
    answers: list[tuple[str, str]] = []
    for index, question in enumerate(st.session_state.questions):
        answers.append((question, st.text_input(question, key=f"answer_{index}")))

    with st.form("draft_form"):
        st.markdown("**Your details**")
        col_name, col_tone = st.columns(2)
        name = col_name.text_input("Your name")
        tone = col_tone.selectbox("Tone", ["Firm but polite", "Formal", "Friendly"])
        address = st.text_input("Your address (optional)")
        submitted = st.form_submit_button("Draft my response", type="primary")

    if submitted:
        if not selected:
            st.warning("Pick at least one ground.")
        else:
            with st.spinner("Drafting and fact-checking…"):
                result = agent.draft_and_verify(
                    llm,
                    letter_text=st.session_state.letter_text,
                    entities=entities,
                    grounds=selected,
                    answers=answers,
                    identity={"name": name, "address": address, "tone": tone},
                )
            st.session_state.draft_result = result
            st.session_state.draft_grounds = selected
            st.session_state.pop("letter_editor", None)
            for key in list(st.session_state.keys()):
                if isinstance(key, str) and key.startswith("check_"):
                    del st.session_state[key]

    draft_result: agent.DraftResult | None = st.session_state.get("draft_result")
    if draft_result:
        st.divider()
        st.subheader("Your response letter")
        letter = st.text_area(
            "Edit before sending", value=draft_result.letter, height=380, key="letter_editor"
        )
        _render_trace(draft_result.trace)
        fact_warnings = set(draft_result.fact_warnings)
        for warning in draft_result.warnings:
            if warning not in fact_warnings:
                st.warning(_escape(warning))
        live_warnings = agent.fact_check(
            letter,
            st.session_state.letter_text,
            str(entities.get("reference_id") or ""),
        )
        if live_warnings:
            st.markdown("**Live fact-check of your edits**")
            for warning in live_warnings:
                st.warning(_escape(warning))
        else:
            st.caption(
                "✅ Live fact-check: amounts, dates, the reference number and placeholders "
                "in the current draft all check out."
            )
        st.markdown("**Send checklist**")
        for index, item in enumerate(draft_result.checklist):
            st.checkbox(_escape(item), key=f"check_{index}")
        col_download, col_save = st.columns(2)
        col_download.download_button(
            "Download letter (.txt)",
            data=letter.encode("utf-8"),
            file_name="response_letter.txt",
            mime="text/plain",
        )
        if col_save.button("Save draft to tracker"):
            store.save_letter(
                document_id=st.session_state.document_id,
                grounds=st.session_state.get("draft_grounds", []),
                letter=letter,
            )
            st.success("Draft saved.")


def _tab_tracker(store: Store) -> None:
    st.subheader("Deadlines")
    items = store.deadline_items()
    if not items:
        st.info("No deadlines yet. Analyze a letter and its deadline will show up here.")
    for item in items:
        days = int(item["days_left"])
        label = f"{days} days left" if days >= 0 else f"{abs(days)} days overdue"
        icon = "🔴" if days < 0 else ("🟠" if days <= 3 else "🟢")
        with st.container(border=True):
            col_a, col_b, col_c = st.columns([3, 1, 0.6])
            col_a.markdown(f"**{_escape(item['summary'] or _doc_label(item['doc_type']))}**")
            col_a.caption(
                _escape(f"{item['issuer']} · {item['reference_id']} · due {item['deadline']}")
            )
            col_b.markdown(f"{icon} {label}")
            if col_c.button("Delete", key=f"delete_{item['id']}"):
                store.delete_document(int(item["id"]))
                st.rerun()

    unparsed = [
        doc
        for doc in store.list_documents()
        if doc.get("deadline") and parse_deadline(str(doc["deadline"])) is None
    ]
    if unparsed:
        joined = "; ".join(_escape(str(doc["deadline"])) for doc in unparsed)
        st.caption(f"Deadlines I could not parse: {joined}")

    st.divider()
    st.subheader("Saved documents")
    documents = store.list_documents()
    if documents:
        st.dataframe(
            [
                {
                    "Saved": doc["created_at"],
                    "Type": _doc_label(doc["doc_type"]),
                    "Issuer": doc["issuer"],
                    "Reference": doc["reference_id"],
                    "Deadline": doc["deadline"],
                }
                for doc in documents
            ],
            width="stretch",
            hide_index=True,
        )
    letters = store.list_letters()
    if letters:
        with st.expander(f"Saved drafts ({len(letters)})"):
            for saved in letters:
                grounds = _escape(saved["grounds"][:80])
                st.caption(f"{saved['created_at']} · {grounds or 'no grounds recorded'}")
                st.text_area(
                    "Draft",
                    value=saved["letter"],
                    height=160,
                    key=f"saved_letter_{saved['id']}",
                    disabled=True,
                    label_visibility="collapsed",
                )
                st.download_button(
                    "Download draft",
                    data=saved["letter"].encode("utf-8"),
                    file_name=f"draft_{saved['id']}.txt",
                    mime="text/plain",
                    key=f"download_draft_{saved['id']}",
                )

    export = {"documents": documents, "letters": letters}
    st.download_button(
        "Download my data (JSON)",
        data=json.dumps(export, indent=2).encode("utf-8"),
        file_name="paperslayer-data.json",
        mime="application/json",
    )

    confirm_clear = st.checkbox("Confirm: delete all saved documents and drafts")
    if st.button("Clear all saved data", disabled=not confirm_clear):
        store.clear_all()
        st.rerun()


def main() -> None:
    _init_state()
    st.markdown(_CSS, unsafe_allow_html=True)
    llm = get_llm()
    store = get_store()

    st.markdown("## 🗡️ PaperSlayer")
    st.caption(
        "Slay your paperwork: upload a letter, understand it, fight back, and never miss the deadline."
    )

    with st.sidebar:
        st.markdown("### 🗡️ PaperSlayer")
        st.caption("An AI agent for bureaucratic letters.")
        st.info(llm.mode_label)
        st.markdown("**How it works**")
        st.markdown(
            "1. Upload or paste a letter\n"
            "2. The agent explains it and plans your pushback\n"
            "3. Draft a response and fact-check it\n"
            "4. Track the deadline"
        )
        st.divider()
        st.caption("PaperSlayer is not a lawyer. It gives general information, not legal advice.")

    tab_explain, tab_fight, tab_tracker = st.tabs(
        ["1 · Explain my letter", "2 · Fight back", "3 · Deadline tracker"]
    )
    with tab_explain:
        _tab_explain(llm, store)
    with tab_fight:
        _tab_fight(llm, store)
    with tab_tracker:
        _tab_tracker(store)


main()
