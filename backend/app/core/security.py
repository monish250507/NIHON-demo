from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from .config import settings

_ph = PasswordHasher()


def hash_password(pw: str) -> str:
    return _ph.hash(pw)


def verify_password(pw: str, hashed: str) -> bool:
    try:
        return _ph.verify(hashed, pw)
    except (VerifyMismatchError, Exception):
        return False


def now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def make_access_token(user_id: str, session_id: str) -> str:
    exp = datetime.now(timezone.utc) + timedelta(minutes=settings.access_ttl_min)
    payload = {"sub": user_id, "sid": session_id, "exp": exp, "jti": uuid.uuid4().hex}
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def decode_access_token(token: str) -> dict:
    return jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])


def new_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def hash_token(tok: str) -> str:
    return hashlib.sha256(tok.encode()).hexdigest()
