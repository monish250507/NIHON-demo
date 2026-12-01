# NIHON

A Duolingo-style app for learning Japanese: short lessons for JLPT N5 to N1, XP, hearts, streaks and a study-buddy chatbot.
**It installs on a phone like an app and keeps working offline.** FastAPI backend, React (Vite) frontend.

More detail: [plan.md](plan.md) (design), [guardrails.md](guardrails.md) (what the AI may and may not do), [problems.md](problems.md) (bugs found, fixes, open issues).

## What it does

- **Sign up:** email, guest, or Google (stub). **Onboarding is asked again at every login**, so each login can pick a different level and get that level's plan and Lesson 1.
- **Lesson 1 for N5, N4, N3, N2, N1** (N4 to N1 are marked beta until a Japanese speaker reviews them). Ten exercise types: new word, multiple choice, listen and choose, matching pairs, word-bank sentences, type what you hear, speak it, fill in the blank, reading, dialogue reply.
- **Points:** +10 XP per correct answer, +5 combo bonus every 3 in a row, 5 hearts. A wrong answer shows the correct answer and a reason, costs a heart, and the question comes back at the end for +5. A perfect lesson earns +20.
- **After the lesson:** results screen, streak screen with a 7-day calendar, dashboard.
- **Every Japanese option shows its romaji** (matching pairs excepted).
- **Voice:** natural Japanese audio from the server (free edge-tts voice, cached). Speaking is press 🎤 to talk, press ⏹ to stop.
- **Sensei Taro chatbot** answers questions about words, spelling, pronunciation and builds sentences. It only helps with learning Japanese ([guardrails.md](guardrails.md)).
- **Learning plan** written by the AI from your onboarding answers, with guardrails and a built-in fallback per level.

## Run it

### On this computer (development)

Backend, port 8000:
```powershell
cd backend
.\.venv\Scripts\python -m uvicorn app.main:app --port 8000
```
Frontend with hot reload, port 5173:
```powershell
cd frontend
npm run dev
```
Open http://localhost:5173

### As the installed app, and on a phone

One command builds the app and serves it on your Wi-Fi:
```powershell
powershell -ExecutionPolicy Bypass -File tools\run_phone.ps1
```
Then:

1. On this computer open **http://localhost:8000/phone**. It shows a **QR code** and step-by-step instructions.
2. Put the phone on the **same Wi-Fi** and scan the code (or type the address shown, for example `http://192.168.1.6:8000`).
3. Windows may ask to allow Python on private networks. Click **Allow**.
4. Phones only allow installing apps, offline mode and the microphone on secure (https) pages. For testing on a home network (Android Chrome): open `chrome://flags/#unsafely-treat-insecure-origin-as-secure`, add your address, set it to **Enabled**, tap **Relaunch**. Then open the address, log in, and choose **Install app** from the menu (or the **Install NIHON** button in the app).
5. Open the app once while online and wait for "Lesson saved on this phone". After that it works with no internet.

iPhone: Safari has no such flag, so it needs an https address (a hosted copy or a secure tunnel). Then Share, Add to Home Screen.

## Offline mode: how it works

| Piece | Where it lives |
|---|---|
| App files (page, scripts, styles, icons) | Service worker cache, so the app opens with no internet |
| Lesson with answer keys, plus the lesson's audio clips | On-device storage (IndexedDB), downloaded after login |
| Your session snapshot (name, level, plan, streak, XP) | On-device storage, so the app starts offline |
| Finished lessons waiting to upload | On-device queue, tagged with your user id |

- **Playing offline:** the lesson is scored on the phone with the same rules as the server, so you get instant feedback and a provisional XP and streak.
- **Syncing:** when you are online again the phone uploads what you answered. **The server re-scores every attempt**, so XP and streaks cannot be edited on the phone. Retries never pay twice (each attempt has an id).
- **Not available offline:** the full AI chatbot and plan creation (the chatbot still looks up the words in your lesson), logging in for the first time, and speaking (browser speech recognition needs internet).
- **Updating:** a new version shows an "Update" banner. It never reloads in the middle of a lesson.
- **Logging out** keeps unsent lessons on the phone and uploads them the next time that learner logs in.

## Settings

Copy `backend/.env.example` to `backend/.env` and fill in:

| Setting | What it is |
|---|---|
| `OPENROUTER_API_KEY` | Your OpenRouter key (plans and chatbot). Without it the app uses built-in plans and answers only from lesson vocabulary |
| `OPENROUTER_MODEL` | Model name, default `openai/gpt-4o-mini` |
| `JWT_SECRET` | A long random string that signs logins. Use your own, never share it |
| `GOOGLE_TTS_API_KEY` | Optional. Uses Google Cloud TTS first, otherwise the free edge-tts voice |
| `SERVE_UNREVIEWED` | `false` hides the beta N4 to N1 lessons |
| `COOKIE_SECURE` | `true` when served over https |

## Tests

```powershell
cd backend
.\.venv\Scripts\python -m pytest -q
```
83 tests: sign-in and sessions, plan and chat guardrails (red-team cases), scoring, streaks, offline sync (tampering, duplicates, old and future timestamps), voice endpoint, security headers.

## Project layout

```
backend/    FastAPI app (app/api, app/services, app/content), tests, tts_cache (generated audio)
frontend/   React + Vite + service worker (src/lib: storage, offline engine, sync, audio)
tools/      run_phone.ps1 (build and serve on Wi-Fi), make_icons.py, parity checks
```

## Known limits

See [problems.md](problems.md). The main ones: N4 to N1 content is unreviewed, voice quality and the microphone are not yet verified on a real phone, the free edge-tts voice is an unofficial service, and memory-based caching and rate limits reset on restart.
