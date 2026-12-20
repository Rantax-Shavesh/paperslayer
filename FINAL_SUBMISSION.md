# PaperSlayer - final submission kit

Everything you need to submit, in one file. Fill the `<...>` links in at the end.

| Item | Value |
|---|---|
| Hackathon | SLAY HACKS 2026 (Devpost: https://slayy-hacks.devpost.com) |
| Deadline | **Dec 25, 2026, 5:00 pm EST = Dec 26, 3:30 am IST** - submit a day early |
| Project | PaperSlayer |
| Repo | `D:\OPENCODE\paperslayer` (git initialized) -> `<your GitHub URL>` |
| Live demo | `<Streamlit Cloud URL>` |
| Video | `<YouTube/Vimeo unlisted URL>` |

---

## 1. Devpost copy (paste-ready)

**Project name**

PaperSlayer

**Tagline**

An AI agent that reads bureaucratic letters, explains them, plans your pushback, drafts the response and tracks the deadline.

**Inspiration**

Parking tickets, insurance denials, landlord notices and refund disputes share the same design flaw: they are written to be understood by the sender, not the recipient. The deadline is buried, the jargon is thick, and missing it is expensive. Professional help is overkill for a $75 ticket, and doing nothing is worse. We wanted an agent on the little guy's side.

**What it does**

PaperSlayer runs a four-step agent pipeline on any uploaded letter (PDF/TXT/pasted text):

1. **Read** - extracts document type, issuer, reference number, amount, deadline, key facts, exact quotes and a plain-English explanation.
2. **Plan** - proposes grounds for contesting and asks clarifying questions.
3. **Draft** - writes a firm, polite response letter using only the original letter's facts and your answers.
4. **Verify** - fact-checks every amount, date and reference in the draft against the original, flags leftover placeholders, and produces a send checklist.

Every analyzed letter lands in a deadline tracker with days remaining.

**How we built it**

- Python + Streamlit UI with a document-inspired theme (paper, ink, stamp red)
- A provider-agnostic LLM client for any OpenAI-compatible chat completions API
- A deterministic offline fallback ("mock brain") so the app and demos work with or without an API key
- SQLite storage scoped per browser session - derived facts and saved drafts only, never the raw letter
- pytest (43 tests) plus a deterministic eval harness over the sample letters

**Challenges we ran into**

- Making LLM output safe to render: strict JSON normalization plus fallbacks for malformed replies.
- Keeping the demo bulletproof: the offline brain mirrors the live pipeline so nothing depends on the network.
- Hallucinated numbers: a deterministic fact-check pass diffs amounts, dates, the reference number and placeholders in the draft against the source letter.

**Accomplishments we're proud of**

- A complete explain -> fight -> verify -> track loop in a single app.
- Works fully offline for the demo, yet uses a real model when configured.
- Privacy-conscious storage: no raw letters in the database.
- A test suite that drives the actual Streamlit app, plus a graded pipeline eval.

**What we learned**

- Agents are as much about guardrails as prompts: normalization, fallbacks and fact-checking carry the reliability.
- A boring regex can outperform a model for verification - use the model for judgment, code for checks.

**What's next**

- OCR for scanned letters
- Jurisdiction-aware templates and evidence checklists
- Email/calendar exports for deadlines
- Authentication and per-user storage

**Built with**

python, streamlit, sqlite, openai-compatible-llm, pytest

---

## 2. Demo video (2-4 min)

Full second-by-second plan: `docs/DEMO_SCRIPT.md`.

- 0:00-0:20 hook: show the ticket, scroll to the buried deadline
- 0:20-0:40 one-liner
- 0:40-2:20 live demo: explain -> fight back -> verify -> tracker (use the Parking Ticket sample)
- 2:20-2:50 how it works: 4-step pipeline, offline fallback, fact-check, privacy
- 2:50-3:00 close + link

Recording tips: fresh database, dark browser chrome clean, unlisted YouTube upload, test the link in incognito.

---

## 3. Screenshots to capture

1. Home: hero + upload + sample loader
2. After analyzing `Parking Ticket`: metrics (issuer, $75.00, Jan 2 deadline), explanation, quotes
3. Fight back: drafted letter + send checklist
4. (optional) Deadline tracker with a couple of items

---

## 4. Rubric map (use it in the submission text and video)

| Criterion | Weight | What we show | Evidence |
|---|---|---|---|
| Innovation & Creativity | 30 | Agentic loop for a real-world pain, not a chat wrapper; deterministic self-verification; works offline | `src/agent.py`, offline brain, fact-check warnings |
| Technical Execution & Complexity | 30 | Modular pipeline, strict output normalization, retries with fallbacks, per-session SQLite, 43 tests, eval harness, CI | `tests/`, `evals/`, `scripts/eval_pipeline.py`, `.github/workflows/ci.yml` |
| Design & User Experience | 20 | Three-tab journey with clear next steps, sample loader, agent trace, editable draft, downloads, escaped output | `app.py`, theme |
| Presentation & Impact | 20 | Sharp problem story, README + docs, 3-min video, live demo, general-information stance | `README.md`, `docs/` |

---

## 5. Judge Q&A prep

**"Isn't this just a ChatGPT wrapper?"**
No - it's a product loop with structured extraction, strategy, drafting and verification. The verification step is deterministic code, not another model call, and the app tracks deadlines across documents.

**"Is this legal advice?"**
No. It gives general information and always says so. It drafts; the human reviews, edits and sends.

**"How do you stop hallucinations?"**
Three layers: evidence-constrained prompts, strict JSON normalization, and a fact-check pass that flags any amount, date, reference number or placeholder that doesn't check out against the source letter.

**"What AI/ML is actually used?"**
An LLM pipeline with structured outputs over any OpenAI-compatible endpoint. The offline brain is deterministic heuristics that mirror the pipeline, so the app works keyless.

**"What about privacy?"**
Per-session SQLite, no raw letter persisted, no logging of contents, secrets only from env/.env or Streamlit secrets.

**"Who pays for it / impact?"**
Students and anyone facing low-stakes bureaucracy. Natural freemium B2C, or a partner tool for legal-aid organizations.

**"What would you do with more time?"**
OCR, jurisdiction-aware templates, evidence checklists, calendar export, auth.

---

## 6. Final checklist

- [ ] GitHub repo public (`NEXT_STEPS.md` step 1)
- [ ] App deployed on Streamlit Community Cloud (step 2)
- [ ] (Optional) live-model secrets configured (step 3)
- [ ] Screenshots saved (step 4)
- [ ] Video recorded and uploaded (step 5)
- [ ] Devpost form filled with this file's copy (step 6)
- [ ] Submitted **before Dec 25, 5:00 pm EST / Dec 26, 3:30 am IST**
- [ ] Confirmation email received

If anything breaks, open the PaperSlayer session and paste the error.
