from __future__ import annotations

import logging
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlmodel import Session, text

from .api import auth, chat, lesson, onboarding, phone, tts
from .core.config import settings
from .db import engine, init_db
from .services.accounts import cleanup

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("nihon.http")

APP_CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "font-src 'self' data:; img-src 'self' data: blob:; media-src 'self' blob:; "
    "connect-src 'self'; worker-src 'self'; manifest-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
)
_DEFAULT_SECRET = "dev-only-change-me-please-32-bytes-min"


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.jwt_secret == _DEFAULT_SECRET:
        log.warning("JWT_SECRET is the built-in development value. Set a long random JWT_SECRET in backend/.env before deploying.")
    if not settings.openrouter_api_key:
        log.warning("OPENROUTER_API_KEY is empty: plans use built-in templates and chat answers only from lesson vocabulary.")
    init_db()
    try:
        with Session(engine) as db:
            cleanup(db)
    except Exception:  # noqa: BLE001 - housekeeping must never stop the server from starting
        log.exception("startup cleanup failed")
    yield


app = FastAPI(title="NIHON API", lifespan=lifespan)

# The Android app (a WebView) calls this server from one of these origins. Everything else must be listed in CORS_ORIGINS.
APP_ORIGINS = ["http://localhost", "https://localhost", "capacitor://localhost"]
ORIGINS = sorted({o.strip() for o in settings.cors_origins.split(",") if o.strip()} | set(APP_ORIGINS))

app.add_middleware(
    CORSMiddleware,
    allow_origins=ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "X-Requested-With", "X-Client", "X-Refresh-Token"],
)


@app.middleware("http")
async def observe_and_secure(request: Request, call_next):
    rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
    started = time.time()
    resp = await call_next(request)
    resp.headers["X-Request-Id"] = rid
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path.startswith("/api/"):  # JSON and audio only: nothing may load or run from an API response
        resp.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
    else:  # the app itself: only our own scripts, styles and fonts; audio blobs allowed
        resp.headers["Content-Security-Policy"] = APP_CSP
    resp.headers.setdefault("Cache-Control", "no-store")  # API responses are user-specific unless a route says otherwise
    # one structured line per request; never the body, the token or the email
    log.info("rid=%s %s %s -> %s %dms", rid, request.method, request.url.path, resp.status_code, int((time.time() - started) * 1000))
    return resp


app.include_router(auth.router)
app.include_router(onboarding.router)
app.include_router(lesson.router)
app.include_router(chat.router)
app.include_router(tts.router)
app.include_router(phone.router)


@app.get("/healthz")
def healthz():
    return {"ok": True, "llm_configured": bool(settings.openrouter_api_key)}


@app.get("/readyz")
def readyz():
    with Session(engine) as s:
        s.exec(text("select 1"))
    return {"ready": True}


# ---------------------------------------------------------------- the installed app (built frontend)
# One origin for the API and the app: the phone only needs one address, and cookies and the service worker just work.
_DIST = (Path(__file__).resolve().parents[2] / "frontend" / "dist")


_FILE_EXT = {".apk", ".js", ".css", ".map", ".png", ".jpg", ".jpeg", ".gif", ".svg", ".ico", ".json", ".webmanifest", ".mp3", ".woff", ".woff2", ".txt", ".zip"}

if _DIST.exists():
    _ROOT = _DIST.resolve()

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(404, "not_found")
        target = (_ROOT / full_path).resolve()
        if full_path and target.is_file() and _ROOT in target.parents:  # never serve anything outside dist
            file = target
        elif Path(full_path).suffix.lower() in _FILE_EXT:
            raise HTTPException(404, "not_found")  # a missing .apk/.js/.png must not come back as the web page
        else:
            file = _ROOT / "index.html"  # client-side routes
        headers = {"Cache-Control": "public, max-age=31536000, immutable"} if "assets" in file.parts else {"Cache-Control": "no-cache"}
        return FileResponse(file, headers=headers)
