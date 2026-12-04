# NIHON: Production-ready plan

**Where things stand:** NIHON works well for one person on one laptop (plus phones on the same Wi-Fi). This document is the plan for turning it into something real users can rely on over the internet. Nothing here is built yet unless it says so. The diagrams are in [architecture.md](architecture.md).

## 0. Gap summary: today vs. production

| Area | Today | Production needs |
|---|---|---|
| Hosting | Laptop, `uvicorn`, one process | Container(s) on a cloud host, restart on crash, health checks (`/healthz`, `/readyz` exist) |
| Address | `http://<laptop Wi-Fi address>:8000`, changes with DHCP | Stable domain name with HTTPS |
| Database | SQLite file, auto-migration at start | PostgreSQL, real migrations (Alembic), automated backups |
| Cache / rate limits | In memory, reset on restart, per process | Redis, shared by all instances |
| Audio cache | `tts_cache/` folder on disk | Object storage (S3-compatible) behind a CDN |
| Secrets | `backend/.env` | Secret manager, rotation, no `.env` on servers |
| Auth | JWT 15 min + rotating refresh token, argon2, reuse detection (done) | Add email verification, password reset, optional sign-in with Google/Apple |
| Android app | Debug-signed APK, cleartext `http`, installed by QR | Release-signed app bundle on Google Play, `https` only, no cleartext |
| Monitoring | One log line per request | Central logs, metrics, alerts, error tracking |
| Content | N5 reviewed by us; N4 to N1 unreviewed | Native-speaker review of all levels |
| Legal | None | Privacy policy, terms, data deletion (delete-account endpoint exists), consent for the microphone and AI use |

## 1. Phases (do them in this order)

### Phase A: Make the code safe to scale (no new servers yet)

1. **Move shared state out of memory.** Put `core/cache.py` behind an interface with two back-ends: in-memory (default) and Redis (when `REDIS_URL` is set). Covers the chat first-message cache, rate limits, the LLM circuit breaker state and the `attempt_lock`.
   - Why: with 2+ instances, an in-memory lock lets two requests double-count an answer, and rate limits become per-instance.
2. **Add Alembic migrations.** Replace `_add_missing_columns` in `db.py` with versioned migrations. Keep the auto-migration only for local development.
3. **Make the database URL a setting** (`DATABASE_URL`), tested against both SQLite and PostgreSQL in the test suite.
4. **Audio to object storage.** `services/tts.py` writes to a storage interface (local folder or S3). Serve audio through signed URLs or the CDN.
5. **Config hardening.** In production mode (`ENV=production`) the server refuses to start if `JWT_SECRET` is the default, CORS contains `*`, or the database is SQLite.
6. **Structured JSON logs** with the request id already in place; add user id (hashed) and latency.
7. **Graceful shutdown and timeouts** (uvicorn/gunicorn workers, request timeout, max body size).

Done when: tests pass on SQLite and PostgreSQL, and two server instances behind one address behave like one.

### Phase B: HTTPS and a real address

1. Buy or pick a domain, for example `api.nihon.example`.
2. Put the server behind a reverse proxy or managed load balancer that terminates TLS (Caddy, Nginx, or a cloud load balancer). Redirect `http` to `https`; send HSTS.
3. Cookies: `Secure`, `HttpOnly`, `SameSite` set correctly for the final domain.
4. Android: set `androidScheme` to `https`, remove `usesCleartextTraffic`, and bake the **domain** into the app instead of a Wi-Fi address. This removes the whole "the laptop's address changed" problem (see problem notes in [problems.md](problems.md)).
5. Keep a "server address" setting hidden behind a developer toggle for testing.

### Phase C: Container, deploy, and environments

1. `Dockerfile` for the API (Python 3.11+, non-root user, `pip install -r requirements.txt`). Build the frontend in an earlier stage and copy `dist` in, or host the website on a CDN (static hosting) and keep the API separate.
2. `docker-compose.yml` for local "production-like" runs: API + PostgreSQL + Redis.
3. Three environments: **dev** (laptop), **staging** (same as production, test data), **production**.
4. CI pipeline (GitHub Actions): on every pull request run pyflakes, backend tests, frontend build, `npm audit` (fail on high), and the offline parity check. On merge to main: build image, push, deploy to staging, run smoke tests, then manual approval to production.
5. Zero-downtime deploys: rolling update, `/readyz` as the readiness probe, database migrations run before the new version starts and are backwards compatible for one release.

### Phase D: Security review (before real users)

1. Dependency scanning (`pip-audit`, `npm audit`, Dependabot); upgrade the vite/esbuild dev-tool issues listed in problems.md.
2. Re-run the chat red-team cases in [guardrails.md](guardrails.md) against the real model and add new ones from logs.
3. Rate limits per user **and** per IP on login, sign-up, chat, TTS and onboarding; account lockout or slow-down after repeated failures.
4. Abuse cost controls: daily LLM/TTS budget per user and globally, with a clean fallback (templates, local vocabulary, browser voice) when the budget is spent.
5. Email verification and password reset (needs an email provider). Guests keep the 30-day clean-up.
6. Penetration test or at least an OWASP ASVS checklist pass. Check: IDOR on attempt ids, token reuse, CSRF header on cookie routes, CSP, file-path traversal on the static route.
7. Backups encrypted; a restore **tested**, not assumed.

### Phase E: Observability and operations

1. **Metrics:** requests per route, error rate, p50/p95/p99 latency, LLM and TTS latency and failure rate, circuit-breaker state, active users, lessons completed, sync-queue replays.
2. **Alerts:** health check failing, error rate above 2%, p95 above 1.5 s on lesson routes, LLM failure above 20%, disk or database nearly full, certificate expiring.
3. **Error tracking** in both the server and the app (Sentry or similar), with personal data scrubbed.
4. **Dashboards** for the metrics above and a one-page runbook: "server down", "database full", "LLM provider down" (fallbacks switch automatically), "bad deploy" (roll back to the last image).
5. Service goals to start with: 99.5% monthly availability for lesson routes; chat and plan may degrade to fallbacks without counting as downtime.

### Phase F: Performance and scale

Rough capacity plan (to be measured, not trusted): lessons are mostly reads of static content plus small writes; the expensive calls are the LLM and TTS, which are rate-limited and cached.

1. Load-test with k6 or Locust: login, start lesson, 10 answers, complete, sync. Target 200 concurrent users on 2 small instances with p95 under 500 ms (excluding LLM and TTS calls).
2. Database: indexes on `user_id`, `attempt_id`, `client_id`; connection pooling; keep attempt answers pruned (already cleaned after 1 day when unfinished).
3. Cache: lesson content and offline packs (immutable per version) at the CDN; chat first-message answers in Redis.
4. The offline-first design already cuts server load: after the pack is downloaded, answers are scored on the device and uploaded once.
5. Scale-out rule: more API containers first; database read replicas only when measurements say so.

### Phase G: Ship the Android app properly

1. Generate a release signing key; store it in a safe place (losing it means you cannot update the app).
2. Build an Android App Bundle (`bundleRelease`), not a debug APK. Enable code shrinking.
3. Play Console: developer account, store listing, screenshots, **privacy policy**, data-safety form (account email, learning progress, microphone use, no ads), content rating.
4. Microphone and speech: explain why the permission is asked, keep the "Can't speak now" skip, and mention that speech recognition may use Google's online service.
5. In-app update prompt, minimum supported version check from `/healthz` so very old apps can be told to update.
6. Staged rollout: internal testing, then closed testing (a small group of real learners), then 10% of users, then everyone.
7. iPhone: needs a Mac, an Apple developer account and the iOS Capacitor project. Not planned until Android is stable.

### Phase H: Content and product quality

1. Native-speaker or teacher review of N4 to N1 lesson content and chatbot sample answers; mark reviewed content in the data.
2. Lessons beyond Lesson 1 (each level needs a path, not one lesson). Keep the hand-written spec to builder approach; add a content test that checks every exercise has a correct answer, a reason, and romaji.
3. Accessibility: font scaling, contrast check, screen-reader labels, optional reduced motion.
4. Analytics (privacy-friendly, opt-in): lesson completion, drop-off exercise, hearts lost per exercise type, to tune difficulty.

## 2. Checklist before the first real user

- [ ] HTTPS on a real domain, HSTS on
- [ ] PostgreSQL with tested restore
- [ ] Redis for cache, locks and rate limits
- [ ] Production refuses to start with default secrets
- [ ] Alembic migrations in CI
- [ ] CI green: tests, pyflakes, audit, build
- [ ] Alerts wired to a phone or chat channel
- [ ] LLM and TTS spending limits set
- [ ] Privacy policy, terms, delete-account reachable in the app
- [ ] Release-signed Android bundle in internal testing
- [ ] Load test done and numbers written down
- [ ] Runbook written and someone has practised a rollback

## 3. Rough order and effort

| Phase | Effort (one developer) | Needs money? |
|---|---|---|
| A: code safe to scale | 3 to 5 days | no |
| B: HTTPS and domain | 1 to 2 days | domain (small yearly cost) |
| C: containers, CI, deploy | 3 to 4 days | hosting (small monthly cost) |
| D: security review | 3 to 5 days | optional pen test |
| E: observability | 2 to 3 days | monitoring tools often have free tiers |
| F: performance | 2 to 3 days | no |
| G: Android release | 2 to 4 days | Play developer account (one-time fee) |
| H: content and quality | ongoing | reviewer time |

These are estimates, not promises.

## 4. What is already production-grade in the code

- Password hashing (argon2), short-lived access tokens, rotating refresh tokens with reuse detection, sessions that can be revoked.
- Input limits, JSON schema checks on every LLM answer, five guardrail layers on chat, static fallbacks when the AI is down.
- Security headers and a Content Security Policy that differs for API and pages.
- Health and readiness endpoints, request ids, one log line per request without personal data.
- Idempotent sync with server-side re-scoring, per-attempt locks, startup clean-up.
- Account deletion and a 30-day guest clean-up.
- A test suite (98 tests) covering auth, lessons, chat guardrails, offline sync, the phone page and the app login path.

## 5. What is deliberately not production-grade yet

SQLite, in-memory cache and locks, `http`, debug-signed APK, unofficial edge-tts voice (a licensed TTS service should replace it for a public launch), unreviewed N4 to N1 content, no email verification or password reset, no monitoring.
