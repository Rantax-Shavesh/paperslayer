"""PaperSlayer - Streamlit app.

Upload a bureaucratic letter, get a plain-English explanation, plan a pushback,
draft a response and track the deadline.
"""

from __future__ import annotations

import streamlit as st

from src import agent
from src.ingest import IngestError, extract_text
from src.llm import LLMClient
from src.store import Store

st.set_page_config(
    page_title="PaperSlayer",
    page_icon="🗡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

_CSS = """
<style>
#MainMenu, footer {visibility: hidden;}
.block-container {padding-top: 1.2rem; max-width: 1150px;}
[data-testid="stMetricValue"] {font-size: 1.15rem;}
[data-testid="stSidebar"] {min-width: 310px;}
</style>
"""

_DOC_LABELS = {
    "parking_ticket": "Parking ticket",
    "insurance_denial": "Insurance denial",
    "landlord_notice": "Landlord notice",
    "refund_dispute": "Refund dispute",
    "generic_letter": "Formal letter",
}


@st.cache_resource
def get_llm() -> LLMClient:
    return LLMClient()


@st.cache_resource
def get_store() -> Store:
    return Store()


def _doc_label(doc_type: str) -> str:
    return _DOC_LABELS.get(doc_type, doc_type.replace("_", " ").title())


def _status_icon(status: str) -> str:
    return {"ok": "✅", "fallback": "🟡", "error": "🔴"}.get(status, "•")


def _render_trace(trace: list[agent.TraceEvent]) -> None:
    with st.expander("Agent trace"):
        for event in trace:
            st.markdown(
                f"{_status_icon(event.status)} **Step {event.step} · {event.name}**  \n{event.detail}"
            )


def _render_entities(entities: dict) -> None:
    cols = st.columns(4)
    cols[0].metric("Document", _doc_label(entities["doc_type"]))
    cols[1].metric("Issuer", entities["issuer"] or "Unknown")
    cols[2].metric("Amount", entities["amount"] or "-")
    cols[3].metric("Deadline", entities["deadline"] or "-")
    st.subheader(entities["summary"] or "Letter analyzed")
    st.write(entities["plain_explanation"])
    if entities["key_facts"]:
        st.markdown("**Key facts**")
        for fact in entities["key_facts"]:
            st.markdown(f"- {fact}")
    if entities["quotes"]:
        st.markdown("**From your letter**")
        for quote in entities["quotes"]:
            st.caption(f"“{quote}”")


def _init_state() -> None:
    defaults = {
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
        if key.startswith(prefixes):
            del st.session_state[key]


def _tab_explain(llm: LLMClient, store: Store) -> None:
    st.subheader("Drop the letter on me")
    col_upload, col_paste = st.columns(2)
    with col_upload:
        uploaded = st.file_uploader("Upload a PDF, TXT or MD file", type=["pdf", "txt", "md"])
    with col_paste:
        pasted = st.text_area("…or paste the text", height=180, key="paste_box")

    letter_text = ""
    if uploaded is not None:
        try:
            letter_text = extract_text(uploaded.name, uploaded.getvalue())
        except IngestError as exc:
            st.error(str(exc))
    if pasted.strip():
        letter_text = pasted.strip()

    if st.button("Run the agent", type="primary", disabled=not letter_text.strip()):
        with st.spinner("Reading the letter…"):
            result = agent.run_analysis(llm, letter_text)
        _reset_downstream_state()
        st.session_state.letter_text = letter_text
        st.session_state.entities = result.entities
        st.session_state.grounds = result.grounds
        st.session_state.questions = result.questions
        st.session_state.analysis_trace = result.trace
        st.session_state.document_id = store.save_document(
            filename=uploaded.name if uploaded is not None else "pasted text",
            entities=result.entities,
        )
        st.success("Letter analyzed and saved to your tracker.")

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

    result = st.session_state.get("draft_result")
    if result:
        st.divider()
        st.subheader("Your response letter")
        letter = st.text_area("Edit before sending", value=result.letter, height=380, key="letter_editor")
        _render_trace(result.trace)
        for warning in result.warnings:
            st.warning(warning)
        st.markdown("**Send checklist**")
        for index, item in enumerate(result.checklist):
            st.checkbox(item, key=f"check_{index}")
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
            col_a, col_b = st.columns([3, 1])
            col_a.markdown(f"**{item['summary'] or _doc_label(item['doc_type'])}**")
            col_a.caption(
                f"{item['issuer']} · {item['reference_id']} · due {item['deadline']}"
            )
            col_b.markdown(f"{icon} {label}")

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
            use_container_width=True,
            hide_index=True,
        )
    if st.button("Clear all saved data"):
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
