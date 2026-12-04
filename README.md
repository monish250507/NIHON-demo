# NIHON

*Learn Japanese, one small win at a time.*

A Duolingo-style app for learning Japanese: short lessons for JLPT N5 to N1, XP, hearts, streaks and a study-buddy chatbot.
FastAPI backend, React (Vite) web app, and an **Android app** (Capacitor) that talks to the server running on your laptop.

- **Taro, the mascot**, asks your JLPT level (N5 to N1) and a few other questions at every login. An AI writes your study plan, with guardrails and built-in fallback plans.
- **Lesson 1 for each level** mixes 10 exercise types (new word, multiple choice, listen and choose, matching pairs, word bank, type what you hear, speak, fill in the blank, reading, dialogue).
- **Points:** a wrong answer shows the correct answer and why, costs a heart, and comes back later for half the points. Streaks and a dashboard track progress.
- **Sensei Taro** (chatbot) only answers Japanese-learning questions, behind five guardrail layers. Natural Japanese voice, romaji under options.
- **Offline:** downloaded lessons play without the server, are scored on the device, and sync later.

Topics: japanese, jlpt, language-learning, fastapi, react, vite, capacitor, android, pwa, offline-first, llm, openrouter, guardrails.

| Document | What is in it |
|---|---|
| [plan.md](plan.md) | The original design: users, lessons, system design, auth, caching |
| [architecture.md](architecture.md) | **Architecture diagrams**: the whole system, a request, login, a lesson, chat guardrails, deployment |
| [production.md](production.md) | **Production-ready plan**: what it takes to run this for real users, in phases, with a checklist |
| [guardrails.md](guardrails.md) | What the AI may and may not do |
| [problems.md](problems.md) | Bugs found, fixes, open issues, and what was checked |

---

## Quick start: just the website (no phone app)

Want only the website and the server on your laptop? This is all you need. You can ignore everything about the phone app.

**What you need installed:** Python 3.9 or newer, and Node.js 20 or newer. (No Android Studio, no phone.)

**First time only** (PowerShell, from the project folder):

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
cd ..\frontend
npm install
```

Then open `backend\.env` in a text editor and set two things:
- `JWT_SECRET=` a long random string. Make one with `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
- `OPENROUTER_API_KEY=` your OpenRouter key. **Optional**: leave it empty and everything still works, but the plan uses built-in templates and the chatbot only knows the lesson words.

**Every time you want to use it:**

```powershell
cd frontend
npm run build
cd ..\backend
.\.venv\Scripts\python -m uvicorn app.main:app --port 8000
```

1. Wait until the window says `Application startup complete`.
2. Open **http://localhost:8000** in your browser.
3. Tap **Sign up** (or **Continue as guest**), answer Taro's six questions, play **Lesson 1**, then tap **Ask Taro** to chat.
4. To stop the server, click its window and press **Ctrl+C**.

Good to know:
- This starts the server so **only this laptop** can open it (a phone cannot), which is what you want here.
- If you change the website code, run `npm run build` again and refresh. For live updates while you edit, run `npm run dev` in `frontend` instead and open **http://localhost:5173** (keep the server running too).
- If it says the port is already in use, an earlier server is still running: close it, or use `--port 8001` and open `http://localhost:8001`.
- Check everything works with `cd backend` then `.\.venv\Scripts\python -m pytest -q` (98 tests).

**Parts of the project you can ignore for this:** the `apk\` folder, `frontend\android\`, `tools\build_apk.ps1`, `tools\run_phone.ps1`, and the `/phone` page. They only exist for the phone app.

---

## 1. Where is the phone app file?

| What | Where |
|---|---|
| **The Android app (the file you install)** | **`apk\nihon.apk`** in this project folder (about 4.5 MB) |
| The address the file was built for | `apk\server.txt` |
| Raw Gradle output (same file) | `frontend\android\app\build\outputs\apk\debug\app-debug.apk` |
| **Download link for the phone** | `http://<laptop Wi-Fi address>:8000/download/nihon.apk` (the server must be running) |
| QR code + install steps | `http://localhost:8000/phone` (open it on the laptop) |

How to get the file onto a phone, any one of these:

1. **QR code (easiest):** run the server (section 4), open `http://localhost:8000/phone` on the laptop, scan the "Android app" QR code with the phone camera.
2. **Type the link** in the phone's browser: `http://<laptop Wi-Fi address>:8000/download/nihon.apk`.
3. **USB cable:** phone in developer mode with USB debugging on, then `adb install apk\nihon.apk`.
4. **Copy the file** `apk\nihon.apk` to the phone (cable, Drive, email) and open it there.

`apk\` is **not stored in git** (it is a build output). On a fresh copy of the project, build it first (section 5).

---

## 2. How the pieces fit

```
   Laptop                                           Phone (same Wi-Fi)
   ┌──────────────────────────────┐                 ┌──────────────────────┐
   │ Server (FastAPI) on port 8000│  <── Wi-Fi ──>  │ NIHON Android app    │
   │  • website: localhost:8000   │                 │ (address of the      │
   │  • AI plan, chat, voice      │                 │  laptop is a setting)│
   │  • accounts, points, streaks │                 └──────────────────────┘
   └──────────────────────────────┘
```

- **On the laptop** you can always use the website at **http://localhost:8000**. It needs neither the phone nor Wi-Fi.
Diagrams of the whole system, one request, login, a lesson and the chat guardrails are in [architecture.md](architecture.md).

- **The phone app** needs the laptop's server running and the phone on the **same Wi-Fi**. If the laptop cannot be reached, the app says so ("Can't reach your laptop...") with **Try again** and a way to change the server address. A lesson that was already downloaded keeps working and uploads your result later.

---

## 3. Codebase structure

```
SAYONARA/
├─ README.md            this file
├─ plan.md              design and decisions
├─ guardrails.md        rules for the AI (chatbot and plan); the chat prompt is loaded from here
├─ problems.md          bugs found, how they were fixed, what is still open
│
├─ backend/             the server (Python, FastAPI)
│  ├─ requirements.txt  Python packages
│  ├─ .env              your secrets (NOT in git; copy from .env.example)
│  ├─ nihon.db          the database (created on first start; NOT in git)
│  ├─ tts_cache/        saved Japanese audio (created on demand; NOT in git)
│  ├─ app/
│  │  ├─ main.py        starts the server; security headers, CORS, serves the website
│  │  ├─ models.py      database tables (users, sessions, attempts, streaks, chat...)
│  │  ├─ db.py          database connection and small auto-migration
│  │  ├─ deps.py        login check and rate limits used by every route
│  │  ├─ api/           the "doors" the apps knock on
│  │  │   auth.py         sign up, log in, guest, refresh, log out, delete account (browser cookie + app token)
│  │  │   onboarding.py   Taro's questions and the learning plan
│  │  │   lesson.py       lesson start/answer/complete, offline pack, offline sync, progress
│  │  │   chat.py         the Sensei Taro chatbot
│  │  │   tts.py          Japanese voice audio
│  │  │   phone.py        /phone page, QR codes, /download/nihon.apk
│  │  ├─ services/      the logic behind the doors
│  │  │   plan.py         AI plan + guardrails + built-in fallback plans
│  │  │   chat.py         chatbot guardrails (5 layers)
│  │  │   llm.py          talks to OpenRouter (timeouts, retry, circuit breaker)
│  │  │   attempts.py     scoring: XP, combo, hearts, perfect bonus, locking
│  │  │   lesson.py       checks answers (kana/romaji aware)
│  │  │   streak.py       day streaks using the learner's timezone
│  │  │   tts.py          edge-tts (free) / Google TTS, cached on disk
│  │  │   accounts.py     delete account, startup cleanup
│  │  ├─ content/lesson1.py   Lesson 1 for N5, N4, N3, N2, N1 (10 exercise types)
│  │  └─ core/          config (.env), security (hashing, tokens), cache
│  └─ tests/            98 automatic tests
│
├─ frontend/            the website and the Android app (React + Vite)
│  ├─ package.json      JavaScript packages and scripts
│  ├─ vite.config.js    build settings + the website's offline service worker
│  ├─ capacitor.config.json   Android app settings
│  ├─ dist/             the built website (made by `npm run build`; served by the backend)
│  ├─ android/          the Android project (Capacitor); builds the .apk
│  └─ src/
│     ├─ main.jsx, App.jsx      start-up, screens, "can we reach the laptop?" check
│     ├─ api.js                 all server calls (time limits, app login token)
│     ├─ screens/               Auth, Onboarding, Home, Lesson, Complete
│     ├─ components/            Mascot, Exercises (the 10 types), ChatSheet, UpgradeSheet
│     ├─ lib/
│     │   config.js     server address (Android app) and reachability check
│     │   engine.js     plays a lesson on the device with the same scoring as the server
│     │   store.js      on-device storage (IndexedDB)
│     │   sync.js       downloads the lesson pack, uploads finished lessons
│     │   media.js      audio, microphone (browser and Android), sounds
│     │   localChat.js  offline word lookup for the chatbot
│     └─ styles.css
│
├─ apk/                 nihon.apk, the built Android app (NOT in git)
└─ tools/
   ├─ run_phone.ps1     one command: build website, build app if needed, start the server on Wi-Fi
   ├─ build_apk.ps1     builds the Android app into apk\nihon.apk
   ├─ make_icons.py     draws the app icons
   ├─ native_flow_check.mjs   checks the app's network code against a running server
   └─ parity_check.*    checks phone and server speech scoring agree
```

---

## 4. Run it on localhost (the laptop)

### What you need

- **Windows** with **PowerShell**
- **Python 3.9 or newer**
- **Node.js 20 or newer**
- An **OpenRouter API key** (optional: without it the app uses built-in plans and the chatbot only knows the lesson words)
- For the Android app only: **Android Studio** (it brings the Android SDK and the JDK)

### First time only

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
```

Open `backend\.env` and fill it in:

| Setting | What it is |
|---|---|
| `OPENROUTER_API_KEY` | Your OpenRouter key (plans and chatbot) |
| `OPENROUTER_MODEL` | Model name, default `openai/gpt-4o-mini` |
| `JWT_SECRET` | A long random string that signs logins. Make one with `python -c "import secrets; print(secrets.token_urlsafe(48))"` and never share it |
| `GOOGLE_TTS_API_KEY` | Optional. Uses Google Cloud TTS first, otherwise the free edge-tts voice |
| `SERVE_UNREVIEWED` | `false` hides the beta N4 to N1 lessons (default `true`) |
| `COOKIE_SECURE` | `true` only when served over https |
| `CORS_ORIGINS` | Extra website addresses allowed to call the API (the Android app's own addresses are always allowed) |

Then install the website's packages:

```powershell
cd ..\frontend
npm install
```

### Every time: start it

**Option A, one command (recommended).** From the project folder:

```powershell
powershell -ExecutionPolicy Bypass -File tools\run_phone.ps1
```

It builds the website, builds the Android app if it is missing or the Wi-Fi address changed, and starts the server. Then open **http://localhost:8000**.

**Option B, two windows (for working on the code):**

```powershell
# window 1: the server
cd backend
.\.venv\Scripts\python -m uvicorn app.main:app --port 8000

# window 2: the website with live reload
cd frontend
npm run dev
```

Open **http://localhost:5173** (it talks to the server on port 8000).

The first start creates `backend\nihon.db`. Windows may ask to allow Python on private networks: click **Allow**.

### Try it

1. Open http://localhost:8000, tap **Sign up** (or **Continue as guest**).
2. Answer Taro's six questions (they are asked again every time you log in, so you can pick another level).
3. Play Lesson 1, see your XP and streak, and tap **Ask Taro** to chat.

### Run the tests

```powershell
cd backend
.\.venv\Scripts\python -m pytest -q
```

---

## 5. The Android app

### Get it onto a phone

1. Start the server (section 4). Put the phone on the **same Wi-Fi** as the laptop.
2. On the laptop open **http://localhost:8000/phone** and scan the **Android app** QR code with the phone camera. `NIHON.apk` downloads.
3. Open the file. Android asks to **allow installs from this source** (your browser or Files app). Allow it, then tap **Install**. A Play Protect notice is normal, because the app is not from the Play Store.
4. Open NIHON. Under **Laptop server** check it says your laptop's address and **✓ connected** (tap **Change** if the address is different), then sign up or log in.

Or by USB: `adb install apk\nihon.apk`.

### Build or rebuild the app

You only need this on a fresh copy of the project, or after changing the app code:

```powershell
powershell -ExecutionPolicy Bypass -File tools\build_apk.ps1
```

It builds the website, copies it into the Android project, runs Gradle with Android Studio's JDK 21, and writes `apk\nihon.apk`. The first run downloads Android libraries and takes several minutes; later runs are faster. Add `-Server http://<address>:8000` to build in a different default server address (the default is this laptop's current Wi-Fi address).

### If the phone cannot connect

- **The laptop's Wi-Fi address changes sometimes.** The app then shows "can't reach it". Open `http://localhost:8000/phone` on the laptop to see the current address, then in the app tap **Change** under "Laptop server", type it and tap **Save and test**. Running `tools\run_phone.ps1` again rebuilds the app with the new address built in. To stop this happening, give the laptop a fixed address in your router (look for "DHCP reservation").
- Both devices must be on the same Wi-Fi. Some guest, hotel or office networks stop devices from reaching each other.
- The server must be running and the laptop awake.
- Windows Firewall must allow Python on **private networks**.

### Limits

Android only (an iPhone app needs a Mac). The app is debug-signed, so it is not for the Play Store. It talks to the laptop over plain `http`, which is fine on a home network and not for the internet.

---

## 6. What it does

- **Sign up:** email, guest, or Google (stub). **Onboarding is asked again at every login**, so each login can pick a different level and get that level's plan and Lesson 1. Guests can save their account (email and password) so they can log back in.
- **Lesson 1 for N5, N4, N3, N2, N1** (N4 to N1 are marked beta until a Japanese speaker reviews them). Ten exercise types: new word, multiple choice, listen and choose, matching pairs, word-bank sentences, type what you hear, speak it, fill in the blank, reading, dialogue reply. Every Japanese option shows its romaji.
- **Points:** +10 XP per correct answer, +5 combo bonus every 3 in a row, 5 hearts. A wrong answer shows the correct answer and a reason, costs a heart, and the question comes back at the end for +5. A perfect lesson earns +20. The server re-checks everything, so scores cannot be edited on the phone.
- **Streak** screen with a 7-day calendar, and a dashboard.
- **Voice:** natural Japanese audio from the server (free edge-tts voice, cached). Speaking is press 🎤 to talk, press ⏹ to stop (the Android app uses Android's speech recogniser).
- **Sensei Taro chatbot** answers questions about words, spelling and pronunciation and builds sentences. It only helps with learning Japanese ([guardrails.md](guardrails.md)).
- **AI learning plan** from your onboarding answers, with guardrails and a built-in fallback per level.

## 7. Offline

| Piece | Where it lives |
|---|---|
| Website files | Service worker cache (website only); the Android app has them inside |
| Lesson with answer keys, plus its audio clips | On-device storage, downloaded after login |
| Your session snapshot (name, level, plan, streak, XP) | On-device storage, so the app starts without the server |
| Finished lessons waiting to upload | On-device queue, tagged with your user id |

Playing a downloaded lesson works with no connection. The phone scores it with the same rules as the server, and uploads your answers when the laptop is reachable again. **The server re-scores every attempt**, retries never pay twice, and timestamps are clamped.

Not available without the server: the AI chatbot (it still looks up your lesson words), new plans, first-time login, and speaking on most phones.

## 8. Known limits, and what comes next

**Tip: the laptop's Wi-Fi address can change** (most home routers do this). The app has the address from when it was built. If the phone says "can't reach it", run `tools\run_phone.ps1` (it rebuilds the app when the address changed) or type the new address in the app. A fixed address for the laptop ("DHCP reservation" in the router settings) stops it for good.

To run NIHON for real users over the internet, follow [production.md](production.md).

See [problems.md](problems.md). Main ones: Android only, the app is debug-signed, N4 to N1 content is unreviewed, the microphone and real audio output have not been tried on a real phone, the free edge-tts voice is an unofficial service, and memory-based caching and rate limits reset when the server restarts.
