# NIHON

A Duolingo-style app for learning Japanese: short lessons for JLPT N5 to N1, XP, hearts, streaks and a study-buddy chatbot.
FastAPI backend, React (Vite) web app, and an **Android app** (Capacitor) that talks to the server on your laptop.

More detail: [plan.md](plan.md) (design), [guardrails.md](guardrails.md) (what the AI may and may not do), [problems.md](problems.md) (bugs found, fixes, open issues).

## How the pieces fit

```
   Laptop                                           Phone (same Wi-Fi)
   ┌──────────────────────────────┐                 ┌──────────────────────┐
   │ Server (FastAPI) on port 8000│  <── Wi-Fi ──>  │ NIHON Android app    │
   │  • website: localhost:8000   │                 │ (address of the      │
   │  • AI plan, chat, voice      │                 │  laptop is a setting)│
   │  • accounts, points, streaks │                 └──────────────────────┘
   └──────────────────────────────┘
```

- **On the laptop** you can always use the website at **http://localhost:8000**. It does not need the phone or the Wi-Fi.
- **The phone app** needs the laptop's server running and the phone on the **same Wi-Fi**. If the laptop cannot be reached the app says so ("Can't reach your laptop...") and offers **Try again** and a way to change the server address. A lesson that was already downloaded keeps working and uploads your result later.

## What it does

- **Sign up:** email, guest, or Google (stub). **Onboarding is asked again at every login**, so each login can pick a different level and get that level's plan and Lesson 1. Guests can save their account (email and password) so they can log back in.
- **Lesson 1 for N5, N4, N3, N2, N1** (N4 to N1 are marked beta until a Japanese speaker reviews them). Ten exercise types: new word, multiple choice, listen and choose, matching pairs, word-bank sentences, type what you hear, speak it, fill in the blank, reading, dialogue reply. Every Japanese option shows its romaji.
- **Points:** +10 XP per correct answer, +5 combo bonus every 3 in a row, 5 hearts. A wrong answer shows the correct answer and a reason, costs a heart, and the question comes back at the end for +5. A perfect lesson earns +20. The server re-checks everything, so scores cannot be edited on the phone.
- **Streak** screen with a 7-day calendar, and a dashboard.
- **Voice:** natural Japanese audio from the server (free edge-tts voice, cached). Speaking is press 🎤 to talk, press ⏹ to stop (in the Android app this uses Android's speech recogniser).
- **Sensei Taro chatbot** answers questions about words, spelling and pronunciation and builds sentences. It only helps with learning Japanese ([guardrails.md](guardrails.md)).
- **AI learning plan** from your onboarding answers, with guardrails and a built-in fallback per level.

## Run it

### 1. Start the server on the laptop

```powershell
powershell -ExecutionPolicy Bypass -File tools\run_phone.ps1
```

This builds the website, builds the Android app once if it is missing, and starts the server on your Wi-Fi. It prints three addresses:

| Address | Use |
|---|---|
| `http://localhost:8000` | the website, on the laptop |
| `http://localhost:8000/phone` | the page with the **QR code and the app download** (open it on the laptop) |
| `http://<laptop Wi-Fi address>:8000` | what the phone uses |

Windows may ask to allow Python on private networks the first time. Click **Allow**.

### 2. Put the app on an Android phone

1. Put the phone on the **same Wi-Fi** as the laptop.
2. On the laptop open **http://localhost:8000/phone** and scan the **"Android app"** QR code with the phone camera. `NIHON.apk` downloads.
3. Open the file. Android asks to **allow installs from this source** (your browser or Files app). Allow it, then tap **Install**. A Play Protect notice is normal, because the app is not from the Play Store.
4. Open NIHON. On the first screen check that **Laptop server** shows your laptop's address and **✓ connected** (tap **Change** if the address is different), then sign up or log in.

By USB cable instead: turn on developer mode and USB debugging on the phone, then run `adb install apk\nihon.apk`.

### Rebuilding the Android app

```powershell
powershell -ExecutionPolicy Bypass -File tools\build_apk.ps1
```

Uses the JDK and SDK that come with Android Studio, builds the web app, and writes `apk\nihon.apk`. Add `-Server http://<address>:8000` to bake in a different default address. The laptop's Wi-Fi address can change between days; the app lets you edit it, and the `/phone` page always shows the current one.

### Developing

```powershell
cd backend
.\.venv\Scripts\python -m uvicorn app.main:app --port 8000   # server
cd ..\frontend
npm run dev                                                   # website with hot reload on http://localhost:5173
```

## If the phone cannot connect

- **The laptop's Wi-Fi address changes sometimes.** The app shows "can't reach it". Open `http://localhost:8000/phone` on the laptop to see the current address, then in the app tap **Change** under "Laptop server", type it and tap **Save and test**. Running `toolsun_phone.ps1` again rebuilds the app with the new address built in. To stop this happening, give the laptop a fixed address in your router (look for "DHCP reservation" or "address reservation").
- Both devices must be on the same Wi-Fi. Some guest, hotel or office networks stop devices from reaching each other.
- The server must be running (`tools\run_phone.ps1`) and the laptop awake.
- Windows Firewall must allow Python on **private networks**.
- Check the address in the app (**Change** under "Laptop server") against the one on `http://localhost:8000/phone`.

## Offline

| Piece | Where it lives |
|---|---|
| Website files | Service worker cache (website only); the Android app has them inside |
| Lesson with answer keys, plus its audio clips | On-device storage, downloaded after login |
| Your session snapshot (name, level, plan, streak, XP) | On-device storage, so the app starts without the server |
| Finished lessons waiting to upload | On-device queue, tagged with your user id |

Playing a downloaded lesson works with no connection. The phone scores it with the same rules as the server, and uploads your answers when the laptop is reachable again. **The server re-scores every attempt**, retries never pay twice, and timestamps are clamped.

Not available without the server: the AI chatbot (it still looks up your lesson words), new plans, first-time login, and speaking on most phones.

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
| `CORS_ORIGINS` | Extra website addresses allowed to call the API (the Android app's own origins are always allowed) |

## Tests

```powershell
cd backend
.\.venv\Scripts\python -m pytest -q
```

Covers sign-in and sessions, app (header-token) login, plan and chat guardrails (red-team cases), scoring, streaks, offline sync (tampering, duplicates, old and future timestamps), the app download, locking, cleanup, voice and security headers.

## Project layout

```
backend/    FastAPI app (app/api, app/services, app/content), tests
frontend/   React + Vite web app (src/lib: storage, offline engine, sync, audio, server address)
  android/  Capacitor Android project
apk/        nihon.apk, the built Android app (not in git; made by tools\build_apk.ps1)
tools/      run_phone.ps1, build_apk.ps1, make_icons.py, parity checks
```

## Known limits

See [problems.md](problems.md). Main ones: Android only (an iPhone app needs a Mac), the app is debug-signed (not for the Play Store), N4 to N1 content is unreviewed, voice and microphone quality still need a check on a real phone, the free edge-tts voice is an unofficial service, and memory-based caching and rate limits reset when the server restarts.
