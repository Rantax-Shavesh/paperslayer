# 🗡️ PaperSlayer

**Slay your paperwork.** An AI agent that reads bureaucratic letters, explains them in plain English, plans your pushback, drafts the response letter, and tracks the deadline.

Built for **SLAY HACKS 2026** (theme: Machine Learning/AI · Open Ended · Beginner Friendly).

**Live demo:** https://paperslayer.streamlit.app

| Explain | Fight back |
|---|---|
| ![Explain](docs/screenshots/2-analysis.png) | ![Fight back](docs/video/shots/fight.png) |

---

## The problem

People receive letters that carry real money and real deadlines — parking tickets, insurance claim denials, landlord notices, refund disputes. They are written in jargon, the deadline is buried mid-paragraph, and missing it is expensive: fines grow, claims become final, deposits vanish. Hiring help is overkill for a $75 ticket; doing nothing is worse.

## What it does

| Step | Feature |
|---|---|
| 1 · Explain | Upload a PDF/TXT letter (or paste it) - or, with a live multimodal model, upload a PNG/JPG photo of it. The agent extracts the document type, issuer, reference number, amount at stake, deadline, key facts and plain-English explanation. |
| 2 · Fight back | The agent proposes grounds for contesting, asks a few clarifying questions, and drafts a firm, polite response letter using only facts from the original letter + your answers. |
| 3 · Verify | A fact-check pass flags any amount or date in the draft that does not appear in the original letter, produces a send checklist, and re-runs live as you edit the draft. |
| 4 · Track | Every analyzed letter is saved with its deadline; the tracker shows days remaining. |

## Architecture

```
Streamlit UI (app.py)
        │
        ▼
Agent pipeline (src/agent.py):  read → plan → draft → verify
        │
        ├── LLM client (src/llm.py)  ──► any OpenAI-compatible endpoint
        │        │ fallback
        │        ▼
        │   Offline brain (src/mock_brain.py): regex heuristics + letter templates
        │
        └── SQLite store (src/store.py): derived facts + letters only, never raw text
```

- **Live or offline, always works:** with an API key the pipeline uses a real model; without one it falls back to a deterministic offline brain, so the demo never dies from a network hiccup.
- **Defensive by design:** model output is parsed as JSON with strict normalization (`normalize_entities`); malformed output triggers a fallback instead of a crash.
- **Fact-checked drafts:** every amount/date in a generated letter is diffed against the source letter.

## Project structure

```
paperslayer/
├── app.py                 # Streamlit UI: explain, fight back, deadline tracker
├── src/
│   ├── agent.py           # read -> plan -> draft -> verify pipeline
│   ├── llm.py             # any OpenAI-compatible endpoint + retries/fallbacks
│   ├── mock_brain.py      # deterministic offline brain
│   ├── prompts.py         # prompt templates with injection guards
│   ├── ingest.py          # PDF/TXT/MD -> text
│   ├── dates.py           # shared date parsing
│   └── store.py           # per-session SQLite persistence
├── tests/                 # full test suite, incl. a real Streamlit UI test
├── evals/                 # graded pipeline eval cases
├── scripts/eval_pipeline.py
├── samples/               # 4 sample letters
├── docs/                  # demo script, Devpost copy, appeal playbook
├── check.ps1              # every quality gate in one command
└── FINAL_SUBMISSION.md    # the complete submission kit
```

## Quickstart

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   ·   macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

On Windows you can also just run `.\run.ps1`.

Runs immediately in **offline demo mode**. To use a live model, copy `.env.example` to `.env` and fill in:

```
PAPERSLAYER_API_KEY=...        # your key
PAPERSLAYER_BASE_URL=...       # any OpenAI-compatible endpoint
PAPERSLAYER_MODEL=...         # the model name your endpoint supports
```

Any OpenAI-compatible endpoint works, including a **local Ollama server** for a free, unlimited, private setup (`PAPERSLAYER_BASE_URL=http://localhost:11434/v1`, `PAPERSLAYER_MODEL=qwen3.6:27b-coding`, any non-empty key). Set `PAPERSLAYER_MODEL_DRAFT` to use a stronger model just for drafting the letter.

Add more endpoints as automatic fallbacks (up to 5) - if one fails or is rate-limited, the agent rotates to the next:

```
PAPERSLAYER_FALLBACK_1_API_KEY=...
PAPERSLAYER_FALLBACK_1_BASE_URL=https://api.groq.com/openai/v1
PAPERSLAYER_FALLBACK_1_MODEL=...
```

## Try it

Sample letters are in `samples/`:
- `parking_ticket.txt` — City of Riverton citation RV-48213-B, $75.00
- `insurance_denial.txt` — Northgate Health claim denial NH-2026-119873, $640.00
- `landlord_notice.txt` — security-deposit deductions, dispute deadline
- `refund_dispute.txt` — billing dispute on order SS-88214

The Explain tab also has a one-click sample loader.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

Covers the heuristics, the SQLite store, the full agent pipeline in offline mode, and an end-to-end UI test that drives the real Streamlit app (paste letter → run agent → draft response).

Pipeline evals (deterministic, offline):

```bash
python scripts/eval_pipeline.py
```

Runs every case in `evals/cases.jsonl` through explain → plan → draft → verify and grades each expectation (document type, reference, amount, deadline, letter contents, fact-check warnings).

One command for every gate on Windows: `.\check.ps1` (ruff + mypy + pytest + evals).

## Responsible AI

- **Human in the loop:** PaperSlayer drafts; *you* review, edit and send. Nothing is sent automatically.
- **No invented facts:** the letter writer is instructed to use only the source letter and your answers, and a deterministic fact-check pass flags any amount or date it cannot find in the original.
- **Privacy:** uploaded letters are processed in-session; the database stores only derived fields (type, issuer, reference, amount, deadline) and letters you explicitly save. No raw text, no third-party logging.
- **Not legal advice:** the app gives general information and always says so.

## Limitations & roadmap

- Images/scanned letters need OCR (today: paste the text).
- One letter at a time; multi-document cases are future work.
- **Session-scoped storage:** without a login, each browser session gets its own SQLite file and data disappears when the session ends. Add authentication and per-user storage for a persistent multi-user version.
- Next: jurisdiction-aware templates, evidence attachment checklist, email/calendar export.

## Built with

Python · Streamlit · SQLite · any OpenAI-compatible LLM API · pytest

## License

MIT — see [LICENSE](LICENSE).
