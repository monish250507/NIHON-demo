# NIHON: problems found, fixes, and what is still open

Written after the full build and a review pass. 55 backend tests pass. The flows below were also clicked through in the browser (guest and email signup, onboarding, re-login with a different level, N5 and N3 lessons, chat).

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
| 13 | The installed app showed a blank page | The strict security header meant for the API (`default-src 'none'`) was also sent with the app's own pages, so the browser blocked the app's scripts, styles and service worker | The API keeps the strict header. The app pages get their own policy (own scripts and workers only, Google Fonts allowed). A test now checks both |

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
5. **Matching-pairs XP trusts the client's mistake count**, and `/pair` can be brute-forced. Low stakes (a few XP), but not cheat-proof.
6. **XP can be farmed by replaying a lesson.** There is no diminishing return yet.
7. **Concurrent answers to one attempt are not locked.** Two fast requests could double-count. Fine for one user on SQLite, not for a real deployment.
8. **Cache and rate limits live in memory.** They reset on restart and are not shared between workers. The `Cache` class is the swap point for Redis.
9. **Guardrail limits:** the keyword pre-filter treats anything that mentions "what does" or "mean in" as Japanese-related and skips the cheap classifier, so an off-topic question phrased that way reaches the main model (which still has its own `on_topic` check and the output filter). The injection patterns can also block harmless text that contains "act as".
10. **Registration says "email already taken"**, which reveals that an email is registered.
11. **Guest accounts and abandoned lesson attempts are never cleaned up.**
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
