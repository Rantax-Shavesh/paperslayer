# Devpost submission copy

Paste-ready text for the SLAY HACKS 2026 submission form.

## Project name

PaperSlayer

## Short tagline (elevator pitch)

An AI agent that reads bureaucratic letters, explains them, plans your pushback, drafts the response and tracks the deadline.

## Inspiration

Parking tickets, insurance denials, landlord notices and refund disputes all share the same design flaw: they are written to be understood by the sender, not the recipient. The deadline is buried, the jargon is thick, and missing it is expensive. Professional help is overkill for a $75 ticket, and doing nothing is worse. We wanted an agent that fights on the little guy's side.

## What it does

PaperSlayer runs a four-step agent pipeline on any uploaded letter (PDF/TXT/pasted text):

1. **Read** - extracts document type, issuer, reference number, amount, deadline, key facts, exact quotes and a plain-English explanation.
2. **Plan** - proposes grounds for contesting and asks clarifying questions.
3. **Draft** - writes a firm, polite response letter using only the original letter's facts and your answers.
4. **Verify** - fact-checks every amount and date in the draft against the original letter, and produces a send checklist.

Every analyzed letter lands in a deadline tracker with days remaining.

## How we built it

- Python + Streamlit UI
- A provider-agnostic LLM client for any OpenAI-compatible chat completions API
- A deterministic offline fallback ("mock brain") so the app and demo work with or without an API key
- SQLite for derived facts and saved drafts (never the raw letter text)
- pytest: heuristics, store, full pipeline, and an end-to-end UI test that drives the real Streamlit app

## Challenges we ran into

- Making LLM output safe to render: strict JSON normalization plus fallbacks for malformed replies.
- Keeping the demo bulletproof: the offline brain mirrors the live pipeline so nothing depends on the network.
- Hallucinated numbers: we added a deterministic fact-check pass that diffs amounts and dates in the draft against the source letter.

## Accomplishments that we're proud of

- A complete explain -> fight -> verify -> track loop in a single app
- Works fully offline for the demo, yet uses a real model when configured
- Privacy-conscious storage: no raw letters in the database
- A UI test suite that clicks through the actual app

## What we learned

- Agents are as much about guardrails as about prompts: normalization, fallbacks and fact-checking carry the reliability.
- A boring regex can outperform a model for verification - use the model for judgment, code for checks.

## What's next

- OCR for scanned letters
- Jurisdiction-aware templates and evidence checklists
- Email/calendar exports for deadlines
- Multi-document case files

## Built with

python, streamlit, sqlite, openai-compatible-llm, pytest

---

## Submission checklist (from the hackathon requirements)

- [x] Project name and overview
- [x] Problem and solution
- [x] AI implementation (models/APIs/frameworks)
- [ ] Working demo link (deploy to Streamlit Community Cloud, then paste the URL)
- [x] Screenshots (add 3–4 after deploy)
- [x] Source code (GitHub repo link)
- [ ] Project demonstration video (2–4 min, see `docs/DEMO_SCRIPT.md`)

## Eligibility notes

- Students only, all countries except standard exceptions.
- Individual or team participation allowed.
- If this is your first hackathon, the project is also eligible for the **Best Beginner Hack** prize.
