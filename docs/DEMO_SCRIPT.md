# Demo video script (2–4 minutes)

Record at 1080p, 16:9. Show the real app; no slides except the architecture card at 2:30.
Target: 3:00.

## 0:00–0:20 · Hook (the problem)

> "This is a parking ticket. Seventy-five dollars, and a deadline buried in paragraph three. Insurance denials, landlord notices, refund disputes: same story. Miss the deadline and it gets worse. So we built PaperSlayer."

**Show:** the sample ticket on screen, scroll to the deadline.

## 0:20–0:40 · One-liner

> "PaperSlayer is an AI agent that reads bureaucratic letters, explains them, plans your pushback, drafts your response, and tracks the deadline."

**Show:** the app landing screen.

## 0:40–2:20 · Live demo

1. **Explain** (0:40–1:10): upload `samples/parking_ticket.txt` → show the extracted card: type, issuer, `$75.00`, deadline `January 11, 2027`, reference `RV-48213-B`, plain explanation, quotes.
2. **Fight back** (1:10–1:50): open the grounds, tick two, answer one question ("no signage"), hit *Draft my response* → show the letter, point at the reference number and amount appearing exactly as in the original.
3. **Verify** (1:50–2:10): show the fact-check warnings area (clean) and the send checklist.
4. **Track** (2:10–2:20): switch to the deadline tracker; the ticket shows with days remaining.
5. *(Optional 10s)*: redo step 1 with `insurance_denial.txt` to show it generalizes.

## 2:20–2:50 · How it works

> "Under the hood: a four-step agent pipeline (read → plan → draft → verify) over any OpenAI-compatible model, with a deterministic offline fallback so the demo never breaks. A fact-check pass compares every number and date in the draft against the original letter. Raw letters are never stored: only the facts and drafts you choose to save."

**Show:** the architecture diagram (or the `src/` tree + the agent trace expander).

## 2:50–3:00 · Close

> "PaperSlayer: everyone deserves a fair shot at their own paperwork. One click, and the letter fights back."

**Show:** logo/title card with the live URL and GitHub repo.

---

## Recording checklist

- [ ] Fresh database (`data/paperslayer.db` deleted) so the tracker demo is clean
- [ ] Browser at 100% zoom, dark theme, no personal tabs/bookmarks visible
- [ ] Use the sample letters only (no real personal data)
- [ ] Audio checked; captions optional
- [ ] Upload to YouTube/Vimeo as *unlisted* or public; paste the link into Devpost
