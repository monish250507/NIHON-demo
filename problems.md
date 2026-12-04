# NIHON: problems found, fixes, and what is still open

Written after the full build, a review pass, and the Android app work. 98 backend tests pass. Section 5 is the latest round (why the phone app could not be downloaded, and what was fixed).

## 1. Problems found and fixed

### Bugs in the app (found by the review and by tests)

| # | Problem | Why it mattered | Fix |
|---|---|---|---|
| 1 | Logout was remembered only in the in-memory cache | After a server restart a logged-out access token worked again for up to 15 minutes | `AuthSession.revoked_at` is stored in the database and checked on every request and every refresh |
| 2 | Any exercise could be skipped | Skipping all 19 steps completed a lesson with 0 XP and still extended the streak | Only listen, type-what-you-hear and speak can be skipped (`400 not_skippable` otherwise) |
| 3 | A failed attempt (0 hearts) extended the streak | You could "practise" by failing on purpose | A failed attempt keeps its XP but does not count as a practised day |
| 4 | Login returned faster for unknown emails | Lets an attacker guess which emails are registered by timing | A dummy password hash is verified when the email is unknown |
| 5 | Any string was stored as the user's timezone | Garbage values, and risk of a crash in streak maths | Only real IANA names are stored, otherwise UTC |
| 6 | OpenRouter rejects `response_format` on some models | Every plan and chat call would have silently fallen back to templates | On a 400/404/422 the call is retried once without it |
| 7 | `validate()` crashed when the model returned a non-object | Caught by a red-team test ("not json at all") | Non-dict output is treated as invalid and falls back |
| 8 | The app showed a spinner forever if the server was down at load | Bad first impression, no way out | Errors on load show the login screen |
| 9 | The model's romaji could be wrong (for example "konichiwa") | Teaching a wrong spelling in a spelling app | Known vocabulary overrides the model's romaji. Unknown words are checked with pykakasi and the romaji is dropped if it disagrees |
| 10 | The chatbot refused "frame a basic jaapense sentence that means Welcome to my Soul society!!!" | The typo in "japanese" and the anime reference made the topic check say off-topic. The prompts also never said that writing or translating a sentence is language learning | The pre-filter now catches typos and phrases like "sentence in japanese", the classifier prompt explicitly allows sentence-building requests on any subject, and the chat prompt (`guardrails.md`) asks for the sentence, reading, romaji and a word-by-word breakdown |
| 11 | Answer options showed only Japanese | Learners could not read or pronounce the choices | Every Japanese option and word-bank tile now shows its romaji (hand-written, never from the LLM). Matching pairs were left unchanged, as asked |
| 12 | The microphone stopped by itself after a short pause | Browser speech recognition ends on silence, so learners were cut off mid-word | Press-to-talk: press 🎤 to start, press ⏹ to stop. The recogniser is restarted silently on cut-offs, shows live text while you talk, and has a 45 s safety stop. Tested with a simulated recogniser (3 silent cut-offs, still listening, transcript returned on stop). Not tested with a real microphone |
| 13 | The installed app showed a blank page | The strict security header meant for the API (`default-src 'none'`) was also sent with the app's own pages, so the browser blocked the app's scripts, styles and service worker | The API keeps the strict header. The app pages get their own policy (own scripts, styles, fonts and workers only). A test now checks both |

### Build and tooling problems

| Problem | Cause | Fix |
|---|---|---|
| Two batches of files were silently not written | The shell tool failed on heredocs containing apostrophes ("Let's go", "can't") | Files are written with the file tool instead of shell heredocs |
| Python 3.9 only | `X | None` syntax and some newer libraries do not work | `Optional[...]`, `from __future__ import annotations`, 3.9-safe packages |
| Test database was shared between tests | "email_taken" errors | Tables are dropped and recreated per test, cache cleared |
| Refresh-reuse test did not replay the old token | The cookie jar held two cookies for the same name | The test clears the jar before replaying |
| Test helper picked the wrong speak exercise | Dictionary keyed by type overwrote the first one | The test selects the first speak exercise explicitly |
| Backend served old code after edits | uvicorn was started without reload | Restarted after each backend change |
| Browser test script hit the 45 s tool limit | A long scripted lesson run | The script kept running in the page. I checked the final state afterwards |

### Voice problem (added after testing)

| Problem | Cause | Fix |
|---|---|---|
| The 🔊 buttons were silent | The browser voice only works if the device has a Japanese voice installed. The test machine had none | Japanese audio now comes from the server (`/api/tts`, free edge-tts neural voice `ja-JP-NanamiNeural`), cached on disk. The browser voice is only a fallback. Optional Google Cloud TTS if `GOOGLE_TTS_API_KEY` is set |
| `edge-tts` crashed on import under Python 3.9 | Newest `aiohttp` is not compatible with Python 3.9 | `aiohttp` pinned to 3.10.11 |
| A TTS endpoint could be abused as a free speech proxy | Anyone logged in could send any text | Login required, 90 requests/min, Japanese characters only, 60 characters max |

Caveats: edge-tts is an unofficial client for Microsoft's Edge voice service, so it can change or stop working without notice (the browser voice is the fallback). The speaking exercise (microphone) still uses the browser's speech recognition, which needs Chrome or Edge.

### Design decisions caused by problems

- **Matching pairs:** the browser must not receive the answers, but it needs instant feedback. A `/pair` endpoint checks one pair at a time.
- **Level per login:** the lesson level comes from the login session. Asking for another level returns `403 level_mismatch`.
- **Offline chat:** with no API key, the chatbot answers from the reviewed lesson vocabulary (spellings, meanings, "how do I say…"), so it is still useful and never invents Japanese.

## 2. Still open (not fixed, in order of importance)

1. **The OpenRouter calls have never run against a real key.** The plan, classifier and chat calls are tested with mocks only. Add a key to `backend/.env` and try them.
2. **N4 to N1 lesson content is unreviewed.** I wrote it carefully, but a Japanese speaker should check it. Lessons show a "beta" tag. Set `SERVE_UNREVIEWED=false` to hide them.
3. **Audio and speaking were not tested with a real Japanese voice or microphone.** The in-app browser has neither. Speech recognition only works in Chrome and Edge.
4. **Typed answers use exact matching** (with romaji spelling variants), not LLM lenient grading.
5. **`/pair` can be brute-forced.** (The XP no longer trusts the client's mistake count: matching always counts as clean, fixed in the Android round.) Low stakes, but not cheat-proof.
6. **XP can be farmed by replaying a lesson.** There is no diminishing return yet.
7. **The per-attempt lock lives in one process.** Fixed for one server (two fast requests no longer double-count), but with several server instances it needs Redis (see production.md, phase A).
8. **Cache and rate limits live in memory.** They reset on restart and are not shared between workers. The `Cache` class is the swap point for Redis.
9. **Guardrail limits:** the keyword pre-filter treats anything that mentions "what does" or "mean in" as Japanese-related and skips the cheap classifier, so an off-topic question phrased that way reaches the main model (which still has its own `on_topic` check and the output filter). The injection patterns can also block harmless text that contains "act as".
10. **Registration says "email already taken"**, which reveals that an email is registered.
11. ~~Guest accounts and abandoned attempts were never cleaned up.~~ Fixed: the server cleans them at start-up (attempts older than 1 day, guests idle 30 days).
12. **Google sign-in is a disabled stub.**
13. **Python 3.9 is end-of-life.** Move to 3.11 or newer before deploying.

## 3. Parts of the plan not built yet

Redis, Postgres, CDN and PWA/service-worker caching; the daily-goal ring on the dashboard; the admin role and content-review screen; an `llm_usage` table (calls are logged, not stored); Playwright end-to-end tests; an accessibility audit (labels, focus and reduced motion are in, a full audit is not); more lessons beyond Lesson 1.


## 4. Offline and phone version: what was checked, and what was not

Checked here: a full lesson played with the network blocked (saved on the device, offline banners, streak screen), then reconnected and synced. The server's XP (170) matched the phone's provisional XP. The phone's speech-matching score equals the server's on 12 sample pairs. 83 backend tests pass, including offline sync tampering, duplicates, old and future timestamps.

**Not verified:** the service worker. The browser pane used for testing refuses to register service workers ("unknown error when fetching the script"), and Chrome was not connected. The build produces the worker (16 files precached) and the server sends the right headers, but "reopen the app with no internet" and "Install app" still need a check on your phone. Please test that first.

New open issues:

1. **Phones need https for install, offline and the microphone.** On a home Wi-Fi address (http) Chrome needs the `unsafely-treat-insecure-origin-as-secure` flag (steps are on the `/phone` page). iPhone needs a real https address.
2. **The lesson answers are stored on the phone** so grading works offline. A determined user can read them. The server re-scores everything on sync, so XP cannot be inflated, but they could learn the answers.
3. **A guest account cannot log back in** (no password). If a guest logs out, that account and its progress are unreachable. Upgrade a guest to an email account first (`/api/auth/upgrade`; no screen for it yet).
4. **The phone's storage can be cleared by the browser** if the device runs low on space (persistent storage is requested but not guaranteed). Unsynced lessons would be lost.
5. **The offline chatbot is only a word lookup** from the lesson vocabulary, not the AI.
6. **The first install needs internet** (login, then lesson and audio download). The audio download can be partial if the connection drops. It resumes next time.
7. **The phone clock decides which day an offline lesson counts for.** The server clamps timestamps (never in the future, at most 14 days old), but a wrong clock can still shift a streak day.
8. **Fonts need one online visit** to be cached. Until then the system fonts are used.


## 5. Android app round: why "the app doesn't download", and what changed

**What was wrong.** An Android project and a built `apk/nihon.apk` already existed, but the app could not have worked, and could not be downloaded:

| # | Problem | Cause | Fix |
|---|---|---|---|
| 14 | Opening the download link gave a web page, not an app | There was no `/download/nihon.apk` route, so the catch-all route returned `index.html` for it (and for any missing file, such as a missing `.js` or `.png`) | Real route `GET /download/nihon.apk` (this computer and the Wi-Fi only; correct type and a download filename; 404 if the app is not built). Missing file-like paths now return 404 instead of the web page |
| 15 | The app could not log in | The web code was never changed for the app: every call used a relative `/api/...` path (which inside the phone goes to the phone itself), and login depended on a cookie that a WebView on another origin cannot use | New server address setting (`lib/config.js`), all calls use it, and the app logs in with a refresh token kept in its private storage (`X-Client: native` and `X-Refresh-Token` headers, same rotation and reuse detection as the cookie) |
| 16 | Tests for the app existed but the code did not | 5 tests failed | Implemented the code. All 96 tests pass |
| 17 | The app's requests would have been blocked | CORS did not list the app's origins or headers, and `.env` overrides the defaults | The app origins (`http://localhost`, `https://localhost`, `capacitor://localhost`) and headers are always allowed, added on top of `CORS_ORIGINS` |
| 18 | The microphone could not work in the app | Android's WebView has no web speech API | The app uses the native speech plugin (press to start, press to stop, restarts when Android ends a segment) |
| 19 | When the laptop could not be reached the app just failed | "Wi-Fi is on" is not the same as "the laptop is reachable" | The app checks the laptop every 15 s and when it returns to the front. Login, Home and the lesson show "Can't reach your laptop..." with Try again and an editable address |
| 20 | Guest accounts were a trap | A guest has no password, so logging out lost the account | Warning on Home and on log out, plus a "Save your account" screen (email and password) |
| 21 | Matching-pairs XP trusted a number sent by the phone | The "mistakes" count could not be checked on the server | The count is ignored (a wrong tap is already free in the app) |
| 22 | Two quick requests could count the same answer twice | No locking | One request at a time per attempt (and per sync), with the attempt loaded inside the lock. Tested with 8 parallel answers |
| 23 | Old data piled up | Unfinished attempts and unused guest accounts were never removed | Startup cleanup removes unfinished attempts older than a day and guests unused for 30 days (members and finished lessons are never removed). It already removed 7 stale attempts on the first start |
| 24 | The page needed Google Fonts | The font link needed internet and a third-party request | Nunito is bundled; Google Fonts removed |
| 25 | My own test page and script had broken paths | Windows backslashes in my code turned into control characters (`
| 26 | **The Android app sat on the loading screen for minutes** when the laptop could not be reached (found by running the app on the emulator) | Requests had no time limit. With an old login saved, start-up asked the unreachable address and waited for the phone's own long network timeout, so you never saw "Can't reach your laptop" | Every request now gives up after 10 s (45 s for writing a plan, chat and voice). Start-up first asks `/healthz` (4 s limit) and goes straight to the offline or "Can't reach your laptop" screen if there is no answer. `tools/native_flow_check.mjs` includes a server that never replies and checks the app gives up in about 10 s |
| 27 | The app's built-in laptop address was already out of date | The laptop's Wi-Fi address changed (192.168.1.6 to 192.168.1.8) between building and testing, so a phone would have shown "can't reach it" until someone typed the new address | `build_apk.ps1` records the address it baked in (`apk/server.txt`). `/phone` shows a clear "Heads up" with the new address when they differ, and `run_phone.ps1` rebuilds the app automatically when the address changed. The app's "Change" box always works. Tip: give the laptop a fixed address in your router (a "DHCP reservation") so this stops happening |
`, ``, `	`) | Forward slashes in the page text; scripts rewritten. A test checks the page text |

**The earlier "1h51m" test run** was the laptop sleeping during the run. A normal full run takes about two minutes.

**How the app was checked.** (1) `tools/native_flow_check.mjs` runs the app's own network code against the running server while pretending to be the Android app: address handling, header-token login, refresh rotation, reuse detection, a dead address and a server that never answers (20 checks). (2) The backend has 98 tests. (3) The real app was installed on the Android emulator and driven through its debug connection: it started on the login screen, showed "can't reach it" for an address the emulator could not see and "connected" after switching to the laptop's address (`10.0.2.2:8000`), then guest login, onboarding with an AI-written plan, the lesson pack and audio downloaded to the phone, a full lesson (170 XP, 100%) and "Saved to your account" from the laptop server. The emulator found bug 26. It was slow because the laptop had under 1 GB of free memory, so the microphone, real audio output and the Play Protect screens were not tried there.

**Tooling notes.** `build_apk.ps1` uses Android Studio's JDK 21 (the PC's JDK 23 is too new for this Gradle) and the existing Gradle cache, so no large download was needed. The Android emulator crashed once and was very slow because the laptop had under 1 GB of free memory.

### Still open after this round

1. **The app has not been tried on a real phone.** See the checklist in the README. The real microphone, the Play Protect wording and the phone reaching the laptop across your Wi-Fi are unchecked.
2. **The app is debug-signed**, so Android asks to allow installs from your browser. A Play Store release needs a signing key and a hosted server.
3. **The server address is baked in at build time** (the laptop's Wi-Fi address when the app was built). If it changes, the app shows "can't reach it" and lets you type the new one; `tools/run_phone.ps1` rebuilds the app automatically with the new default.
4. **HTTP, not HTTPS.** The app allows plain `http` to reach the laptop. That is fine on a home network and not for the internet.
5. **`apk/nihon.apk` is committed in git** from an earlier commit. It is now in `.gitignore`, but already-tracked files stay tracked until you run `git rm --cached apk/nihon.apk`. I did not touch your git history.
6. **`npm audit` shows moderate issues in build tools only** (`esbuild`/`vite` dev server, `glob`/`minimatch` inside the service-worker builder, `tar` inside the Capacitor CLI). They are not in the app that runs on the phone or the laptop (`npm audit --omit=dev` is clean). Fixing the `vite` one needs a major upgrade (vite 8), so I left it.
7. **Android only.** An iPhone app needs a Mac.

## 6. Final check round (December 4)

What was run: all 98 backend tests (pass), `pyflakes` (clean), the frontend build (passes), `tools/native_flow_check.mjs` (20 of 20 checks of the app's network code against the live server), the login page in the browser pane, `/healthz`, `/readyz`, `/phone`, and the app download over the laptop's Wi-Fi address (byte-identical to `apk/nihon.apk`, correct file type).

Found and fixed:

1. **The laptop's Wi-Fi address had changed again** (the app was built for `192.168.1.8`, the laptop was now `192.168.1.7`). A phone with that build would show "can't reach it". The app was rebuilt for the current address and `apk/server.txt` updated. This will keep happening on home routers that hand out changing addresses: either run `tools/run_phone.ps1` (it rebuilds when the address changed) or give the laptop a fixed address in the router ("DHCP reservation"). A domain name over HTTPS removes the problem for good (production.md, phase B).
2. **The server-address box still showed an old example address** (`192.168.1.6`) as its hint. It now shows `http://192.168.x.x:8000`.

Not verified in this round: a real phone, the real microphone, real audio output, and the Android emulator (not started, to save memory).

Where the project goes next: [architecture.md](architecture.md) (diagrams) and [production.md](production.md) (what is needed to run it for real users).
