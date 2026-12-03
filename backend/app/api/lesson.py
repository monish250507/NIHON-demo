from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, List

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlmodel import Session, select

from ..content.lesson1 import LEVELS, SPECS, answer_key, offline_pack, public_lesson
from ..core.config import settings
from ..core.security import now
from ..db import get_session
from ..deps import Ctx, get_ctx, rate_limit, require_onboarded
from ..models import LessonAttempt, UserLevelProgress
from ..services import attempts as A
from ..services import lesson as L
from ..services import streak as S

router = APIRouter(prefix="/api", tags=["lesson"])


class AnswerIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    exercise_id: str
    answer: Any = None
    skipped: bool = False


def _level_ok(level: str, ctx: Ctx) -> str:
    level = level.upper()
    if level not in LEVELS:
        raise HTTPException(404, "unknown_level")
    if level != ctx.auth.level:  # you get the lesson for the level chosen at this login
        raise HTTPException(403, "level_mismatch")
    if not SPECS[level]["reviewed"] and not settings.serve_unreviewed:
        raise HTTPException(403, "content_not_reviewed")
    return level


def _attempt(db: Session, attempt_id: str, ctx: Ctx) -> LessonAttempt:
    a = db.get(LessonAttempt, attempt_id)
    if not a or a.user_id != ctx.user.id:  # same 404 for "not yours" and "doesn't exist"
        raise HTTPException(404, "attempt_not_found")
    return a


@router.post("/lesson/{level}/start", dependencies=[Depends(rate_limit("start", 30, 60))])
def start(level: str, ctx: Ctx = Depends(require_onboarded), db: Session = Depends(get_session)):
    level = _level_ok(level, ctx)
    a = LessonAttempt(user_id=ctx.user.id, level=level, hearts=L.MAX_HEARTS)
    db.add(a)
    db.commit()
    db.refresh(a)
    return {"attempt_id": a.id, "hearts": a.hearts, **public_lesson(level)}


@router.get("/pack/{level}")
def pack(level: str, response: Response, ctx: Ctx = Depends(require_onboarded)):
    """Everything the phone needs to play this level's lesson offline (includes the answer keys)."""
    level = _level_ok(level, ctx)
    p = offline_pack(level)
    response.headers["Cache-Control"] = "private, max-age=3600"
    response.headers["ETag"] = '"%s"' % p["version"]
    return p


@router.post("/attempt/{attempt_id}/answer", dependencies=[Depends(rate_limit("answer", 240, 60))])
def answer(attempt_id: str, body: AnswerIn, ctx: Ctx = Depends(require_onboarded), db: Session = Depends(get_session)):
    with A.attempt_lock(attempt_id):
        a = _attempt(db, attempt_id, ctx)
        try:
            out = A.apply_answer(db, ctx.user, a, body.exercise_id, body.answer, body.skipped)
        except A.AnswerError as e:
            raise HTTPException(e.status, e.code)
        db.commit()
    return out


class PairIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    exercise_id: str
    left: str
    right: str


@router.post("/attempt/{attempt_id}/pair", dependencies=[Depends(rate_limit("pair", 300, 60))])
def pair(attempt_id: str, body: PairIn, ctx: Ctx = Depends(require_onboarded), db: Session = Depends(get_session)):
    """Instant feedback for matching-pairs taps. Scoring still happens on /answer."""
    a = _attempt(db, attempt_id, ctx)
    k = answer_key(a.level).get(body.exercise_id)
    if not k or k["type"] != "match":
        raise HTTPException(404, "unknown_exercise")
    return {"match": k["pairs"].get(body.left) == body.right}


@router.post("/attempt/{attempt_id}/complete")
def complete(attempt_id: str, ctx: Ctx = Depends(require_onboarded), db: Session = Depends(get_session)):
    with A.attempt_lock(attempt_id):  # two quick "complete" calls must pay the bonus once
        a = _attempt(db, attempt_id, ctx)
        if a.status == "failed":
            raise HTTPException(409, "attempt_failed")
        extra = None
        if a.status == "active":
            try:
                extra = A.finalize(db, ctx.user, a)
            except A.AnswerError as e:
                raise HTTPException(e.status, e.code)
            db.commit()
        s = A.summary(db, ctx.user, a)
        if extra:
            s["streak"] = extra["streak"]
        db.commit()
    return s


# ---------------------------------------------------------------- offline sync
class SyncAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    exercise_id: str = Field(max_length=40)
    answer: Any = None
    skipped: bool = False


class SyncAttempt(BaseModel):
    model_config = ConfigDict(extra="forbid")
    client_id: str = Field(min_length=8, max_length=64)
    level: str = Field(max_length=2)
    started_at: datetime
    finished_at: datetime
    answers: List[SyncAnswer] = Field(max_length=300)


class SyncIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    attempts: List[SyncAttempt] = Field(max_length=20)


def _utc_naive(d: datetime) -> datetime:
    return d.astimezone(timezone.utc).replace(tzinfo=None) if d.tzinfo else d


@router.post("/sync/attempts", dependencies=[Depends(rate_limit("sync", 20, 60))])
def sync_attempts(body: SyncIn, ctx: Ctx = Depends(get_ctx), db: Session = Depends(get_session)):
    """Offline attempts are replayed through the same scoring code, so the server stays the authority on XP and streaks.

    The phone only sends what the learner answered; any XP it showed was provisional.
    """
    with A.attempt_lock("sync:" + ctx.user.id):
        return _sync(body, ctx, db)


def _sync(body: SyncIn, ctx: Ctx, db: Session):
    results = []
    n = now()
    for item in sorted(body.attempts, key=lambda x: x.finished_at):
        if item.level not in LEVELS:
            results.append({"client_id": item.client_id, "status": "rejected", "error": "unknown_level"})
            continue
        existing = db.exec(select(LessonAttempt).where(LessonAttempt.user_id == ctx.user.id, LessonAttempt.client_id == item.client_id)).first()
        if existing:  # already synced earlier (a retry after a flaky connection): never pay twice
            results.append({"client_id": item.client_id, **A.summary(db, ctx.user, existing)})
            continue
        started = min(max(_utc_naive(item.started_at), n - timedelta(days=14)), n)
        finished = min(max(_utc_naive(item.finished_at), started), n)
        a = LessonAttempt(user_id=ctx.user.id, level=item.level, hearts=L.MAX_HEARTS, client_id=item.client_id, started_at=started,
                          seconds=int((finished - started).total_seconds()))
        db.add(a)
        db.flush()
        try:
            for ans in item.answers:
                try:
                    A.apply_answer(db, ctx.user, a, ans.exercise_id, ans.answer, ans.skipped)
                except A.AnswerError as e:
                    if e.code in ("already_answered", "attempt_finished"):
                        continue  # duplicates and anything after the hearts ran out are ignored
                    raise
            extra = None
            if a.status == "active":
                extra = A.finalize(db, ctx.user, a, finished_at=finished.replace(tzinfo=timezone.utc))
            res = A.summary(db, ctx.user, a)
            if extra:
                res["streak"] = extra["streak"]
            results.append({"client_id": item.client_id, **res})
        except A.AnswerError as e:
            db.delete(a)
            results.append({"client_id": item.client_id, "status": "rejected", "error": e.code})
    db.commit()
    return {"results": results}


@router.get("/progress")
def progress(ctx: Ctx = Depends(get_ctx), db: Session = Depends(get_session)):
    s = S.get_stats(db, ctx.user.id)
    today = S.local_today(ctx.user.timezone)
    rows = db.exec(select(UserLevelProgress).where(UserLevelProgress.user_id == ctx.user.id)).all()
    db.commit()
    return {
        "total_xp": s.total_xp,
        "streak": S.effective_streak(s, today),
        "longest": s.streak_longest,
        "last_active_date": s.last_active_date,
        "today": today.isoformat(),
        "week": S.week_view(db, ctx.user),
        "levels": {r.level: {"completed": True, "accuracy": r.best_accuracy} for r in rows},
    }
