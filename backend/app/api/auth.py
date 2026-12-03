from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Optional
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, Response
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlmodel import Session, select

from ..core.config import settings
from ..core.security import (
    hash_password,
    hash_token,
    make_access_token,
    new_refresh_token,
    now,
    verify_password,
)
from ..db import get_session
from ..deps import Ctx, get_ctx, rate_limit
from ..models import AuthSession, RefreshToken, User
from ..services.accounts import purge_user

router = APIRouter(prefix="/api/auth", tags=["auth"])
COOKIE = "nihon_rt"


class RegisterIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)
    display_name: str = Field(default="Learner", min_length=1, max_length=40)
    timezone: str = Field(default="UTC", max_length=64)


class LoginIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    timezone: Optional[str] = Field(default=None, max_length=64)


class GuestIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    timezone: str = Field(default="UTC", max_length=64)


class UpgradeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)


def valid_tz(name: Optional[str]) -> str:
    """Only store real IANA timezone names; anything else becomes UTC."""
    try:
        ZoneInfo(name or "UTC")
        return name or "UTC"
    except Exception:  # noqa: BLE001
        return "UTC"


_DUMMY_HASH = hash_password("not-a-real-password")  # so unknown emails cost the same time as wrong passwords


def user_public(u: User) -> dict:
    return {
        "id": u.id,
        "display_name": u.display_name,
        "email": u.email,
        "is_guest": u.is_guest,
        "active_level": u.active_level,
        "timezone": u.timezone,
    }


def is_native(x_client: str) -> bool:
    """The Android app is a WebView on another origin, so it cannot use our cookie; it sends this header instead."""
    return x_client.strip().lower() == "native"


def _issue(db: Session, user: User, auth: AuthSession, response: Response, family: Optional[str] = None, native: bool = False) -> dict:
    tok = new_refresh_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            session_id=auth.id,
            family_id=family or uuid.uuid4().hex,
            token_hash=hash_token(tok),
            expires_at=now() + timedelta(days=settings.refresh_ttl_days),
        )
    )
    db.commit()
    out = {
        "access_token": make_access_token(user.id, auth.id),
        "user": user_public(user),
        "onboarded": auth.onboarded_at is not None,
    }
    if native:
        out["refresh_token"] = tok  # the app keeps it in its private storage
    else:
        response.set_cookie(
            COOKIE,
            tok,
            max_age=settings.refresh_ttl_days * 86400,
            httponly=True,
            secure=settings.cookie_secure,
            samesite="lax",
            path="/api/auth",
        )
    return out


def _new_session(db: Session, user: User) -> AuthSession:
    auth = AuthSession(user_id=user.id)  # onboarding is asked again for every login
    db.add(auth)
    db.commit()
    db.refresh(auth)
    return auth


@router.post("/register", dependencies=[Depends(rate_limit("register", 5, 60))])
def register(body: RegisterIn, response: Response, x_client: str = Header(default=""), db: Session = Depends(get_session)):
    email = body.email.lower()
    if db.exec(select(User).where(User.email == email)).first():
        raise HTTPException(409, "email_taken")
    user = User(
        email=email,
        password_hash=hash_password(body.password),
        display_name=body.display_name.strip() or "Learner",
        timezone=valid_tz(body.timezone),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return _issue(db, user, _new_session(db, user), response, native=is_native(x_client))


@router.post("/login", dependencies=[Depends(rate_limit("login", 8, 60))])
def login(body: LoginIn, response: Response, x_client: str = Header(default=""), db: Session = Depends(get_session)):
    user = db.exec(select(User).where(User.email == body.email.lower())).first()
    # same error for unknown email and bad password
    ok = verify_password(body.password, user.password_hash if user and user.password_hash else _DUMMY_HASH)
    if not user or not user.password_hash or not ok:
        raise HTTPException(401, "invalid_credentials")
    if body.timezone:
        user.timezone = valid_tz(body.timezone)
        db.add(user)
    return _issue(db, user, _new_session(db, user), response, native=is_native(x_client))


@router.post("/guest", dependencies=[Depends(rate_limit("guest", 10, 60))])
def guest(body: GuestIn, response: Response, x_client: str = Header(default=""), db: Session = Depends(get_session)):
    user = User(is_guest=True, display_name="Guest", timezone=valid_tz(body.timezone))
    db.add(user)
    db.commit()
    db.refresh(user)
    return _issue(db, user, _new_session(db, user), response, native=is_native(x_client))


@router.post("/google")
def google():
    raise HTTPException(501, "google_signin_not_configured")


@router.post("/upgrade")
def upgrade(body: UpgradeIn, ctx: Ctx = Depends(get_ctx), db: Session = Depends(get_session)):
    if not ctx.user.is_guest:
        raise HTTPException(400, "not_a_guest")
    email = body.email.lower()
    if db.exec(select(User).where(User.email == email)).first():
        raise HTTPException(409, "email_taken")
    u = ctx.user
    u.email, u.password_hash, u.is_guest = email, hash_password(body.password), False
    db.add(u)
    db.commit()
    return {"user": user_public(u)}


@router.post("/refresh")
def refresh(
    response: Response,
    nihon_rt: Optional[str] = Cookie(default=None),
    x_requested_with: str = Header(default=""),
    x_client: str = Header(default=""),
    x_refresh_token: str = Header(default=""),
    db: Session = Depends(get_session),
):
    if x_requested_with != "nihon":  # simple CSRF guard for the refresh endpoint
        raise HTTPException(403, "csrf")
    native = is_native(x_client)
    token = x_refresh_token if (native and x_refresh_token) else nihon_rt  # a header token only counts from the app
    if not token:
        raise HTTPException(401, "no_refresh")
    row = db.exec(select(RefreshToken).where(RefreshToken.token_hash == hash_token(token))).first()
    if not row:
        raise HTTPException(401, "invalid_refresh")
    if row.revoked_at is not None:
        # reuse of a rotated token: assume theft, kill the whole family and its session
        fam = db.exec(select(RefreshToken).where(RefreshToken.family_id == row.family_id)).all()
        for r in fam:
            r.revoked_at = r.revoked_at or now()
            db.add(r)
        sess = db.get(AuthSession, row.session_id)
        if sess:
            sess.revoked_at = sess.revoked_at or now()
            db.add(sess)
        db.commit()
        raise HTTPException(401, "refresh_reuse_detected")
    if row.expires_at < now():
        raise HTTPException(401, "refresh_expired")
    user, auth = db.get(User, row.user_id), db.get(AuthSession, row.session_id)
    if not user or not auth or auth.revoked_at is not None:
        raise HTTPException(401, "invalid_refresh")
    row.revoked_at = now()
    db.add(row)
    return _issue(db, user, auth, response, family=row.family_id, native=native)


@router.post("/logout")
def logout(response: Response, ctx: Ctx = Depends(get_ctx), db: Session = Depends(get_session)):
    for r in db.exec(select(RefreshToken).where(RefreshToken.session_id == ctx.auth.id)).all():
        r.revoked_at = r.revoked_at or now()
        db.add(r)
    ctx.auth.revoked_at = now()
    db.add(ctx.auth)
    db.commit()
    response.delete_cookie(COOKIE, path="/api/auth")
    return {"ok": True}


@router.delete("/account")
def delete_account(response: Response, ctx: Ctx = Depends(get_ctx), db: Session = Depends(get_session)):
    """Privacy: remove the user and everything stored about them."""
    purge_user(db, ctx.user.id)
    db.commit()
    response.delete_cookie(COOKIE, path="/api/auth")
    return {"ok": True}
