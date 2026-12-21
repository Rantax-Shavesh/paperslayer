# Your next steps to submit PaperSlayer

Everything on the code side is done and tested. These are the steps only **you** can do (they need your accounts).
The full paste-ready kit (Devpost copy, rubric map, Q&A prep, video plan) is in `FINAL_SUBMISSION.md`.

Deadline: **Dec 25, 2026, 5:00 pm EST** (= Dec 26, 3:30 am IST). Submit at least a day early.

| # | Step | Time | Required? |
|---|------|------|-----------|
| 1 | Push the repo to GitHub | 5 min | Yes |
| 2 | Deploy on Streamlit Community Cloud | 10 min | Yes |
| 3 | (Optional) Connect a live model | 5 min | Optional |
| 4 | Take 3 screenshots | 10 min | Recommended |
| 5 | Record the demo video | 1-2 hrs | Yes |
| 6 | Submit on Devpost | 15 min | Yes |

---

## 1. Push to GitHub

Create an empty repo named `paperslayer` on github.com (no README, no .gitignore), then run:

```powershell
cd D:\OPENCODE\paperslayer
git remote add origin https://github.com/<your-username>/paperslayer.git
git branch -M main
git push -u origin main
```

## 2. Deploy on Streamlit Community Cloud

**Done - deployed at https://paperslayer.streamlit.app.** (Steps kept for reference / redeploys.)

1. Go to https://share.streamlit.io and sign in with GitHub.
2. Click **New app** -> pick your `paperslayer` repo -> branch `main` -> main file `app.py`.
3. Click **Deploy**. You get a public URL like `https://paperslayer.streamlit.app`.

The app works with zero configuration (offline demo mode: the deterministic fallback brain).

## 3. (Optional) Connect a live model

In the Streamlit Cloud app settings -> **Secrets**, paste:

```toml
PAPERSLAYER_API_KEY = "your-key"
PAPERSLAYER_BASE_URL = "https://api.openai.com/v1"
PAPERSLAYER_MODEL = "the-model-name-your-key-supports"
```

The app reads environment variables **or** Streamlit secrets. Without them it stays in offline demo mode - fully functional, just template-based.

## 4. Take 3 screenshots

From the deployed app, capture:

1. Home screen (hero + upload)
2. After analyzing `Parking Ticket` (metrics + explanation)
3. The drafted response letter with the send checklist

Save them as `docs/screenshots/1-home.png`, `2-analysis.png`, `3-draft.png` and add them to the README (or just upload them to Devpost).

## 5. Record the demo video (2-4 min)

**Done - https://youtu.be/_XWJFNZhAzk.**

Follow `docs/DEMO_SCRIPT.md` (it has a second-by-second plan and a recording checklist).
Upload to YouTube/Vimeo as **unlisted** (or public) and copy the link.

## 6. Submit on Devpost

1. Open https://slayy-hacks.devpost.com and click **Join hackathon** (if you have not yet).
2. Click **Submit project** and paste the ready-made text from `docs/SUBMISSION.md`.
3. Add: live demo URL, GitHub repo URL, video URL, screenshots.
4. Click **Submit** - and double-check the confirmation email.

---

## Optional sponsor perks

- DevSwarm Pro, 1 month free: coupon `SLAYHACKS2026XDEVSWARM` at https://app.devswarm.ai/account (expires Dec 31, 2026).
- Adaption credits: sign up via https://adaptionlabs.ai/app/auth/referral?ref=slay-hacks

---

## Final checklist

- [ ] Repo is public on GitHub
- [ ] App deployed and the URL opens on your phone
- [ ] Video uploaded and the link works in an incognito tab
- [ ] Devpost project submitted with all fields
- [ ] Submission confirmation received

If any step fails, come back to this session and tell me the error - I'll fix what I can.
