from __future__ import annotations

import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlmodel import Session, text

from .api import auth, chat, lesson, onboarding, tts
from .core.config import settings
from .db import engine, init_db

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("nihon.http")

_DEFAULT_SECRET = "dev-only-change-me-please-32-bytes-min"


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.jwt_secret == _DEFAULT_SECRET:
        log.warning("JWT_SECRET is the built-in development value. Set a long random JWT_SECRET in backend/.env before deploying.")
    if not settings.openrouter_api_key:
        log.warning("OPENROUTER_API_KEY is empty: plans use built-in templates and chat answers only from lesson vocabulary.")
    init_db()
    yield


app = FastAPI(title="NIHON API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "X-Requested-With"],
)


@app.middleware("http")
async def observe_and_secure(request: Request, call_next):
    rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
    started = time.time()
    resp = await call_next(request)
    resp.headers["X-Request-Id"] = rid
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
    resp.headers.setdefault("Cache-Control", "no-store")  # API responses are user-specific unless a route says otherwise
    # one structured line per request; never the body, the token or the email
    log.info("rid=%s %s %s -> %s %dms", rid, request.method, request.url.path, resp.status_code, int((time.time() - started) * 1000))
    return resp


app.include_router(auth.router)
app.include_router(onboarding.router)
app.include_router(lesson.router)
app.include_router(chat.router)
app.include_router(tts.router)


@app.get("/healthz")
def healthz():
    return {"ok": True, "llm_configured": bool(settings.openrouter_api_key)}


@app.get("/readyz")
def readyz():
    with Session(engine) as s:
        s.exec(text("select 1"))
    return {"ready": True}
