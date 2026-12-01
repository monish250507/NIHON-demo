from __future__ import annotations

from dataclasses import dataclass

import jwt
from fastapi import Depends, Header, HTTPException, Request
from sqlmodel import Session

from .core.cache import cache
from .core.security import decode_access_token
from .db import get_session
from .models import AuthSession, User


@dataclass
class Ctx:
    user: User
    auth: AuthSession


def get_ctx(authorization: str = Header(default=""), db: Session = Depends(get_session)) -> Ctx:
    if not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "not_authenticated")
    try:
        data = decode_access_token(authorization[7:])
    except jwt.PyJWTError:
        raise HTTPException(401, "invalid_token")
    user = db.get(User, data["sub"])
    auth = db.get(AuthSession, data["sid"])
    if not user or not auth or auth.user_id != user.id:
        raise HTTPException(401, "invalid_token")
    if auth.revoked_at is not None:  # logged out (stored in the DB, so it survives restarts)
        raise HTTPException(401, "session_revoked")
    return Ctx(user=user, auth=auth)


def require_onboarded(ctx: Ctx = Depends(get_ctx)) -> Ctx:
    if ctx.auth.onboarded_at is None:
        raise HTTPException(409, "onboarding_required")
    return ctx


def rate_limit(name: str, limit: int, window_s: int):
    """Per-user (or per-IP when unauthenticated) fixed-window limiter."""

    def dep(request: Request) -> None:
        ident = request.client.host if request.client else "x"
        auth = request.headers.get("authorization", "")
        if auth:
            try:
                ident = decode_access_token(auth[7:]).get("sub", ident)
            except jwt.PyJWTError:
                pass
        if cache.incr_window(f"rl:{name}:{ident}", window_s) > limit:
            raise HTTPException(429, "rate_limited")

    return dep
