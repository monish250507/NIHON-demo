from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlmodel import Session, select

from ..content.lesson1 import LEVELS, SPECS, answer_key, public_lesson
from ..core.config import settings
from ..core.security import now
from ..db import get_session
from ..deps import Ctx, get_ctx, rate_limit, require_onboarded
from ..models import LessonAttempt, UserLevelProgress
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


@router.post("/attempt/{attempt_id}/answer", dependencies=[Depends(rate_limit("answer", 240, 60))])
def answer(attempt_id: str, body: AnswerIn, ctx: Ctx = Depends(require_onboarded), db: Session = Depends(get_session)):
    a = _attempt(db, attempt_id, ctx)
    if a.status != "active":
        raise HTTPException(409, "attempt_finished")
    keys = answer_key(a.level)
    if body.exercise_id not in keys:
        raise HTTPException(404, "unknown_exercise")
    st = L.load_state(a.state_json)
    eid = body.exercise_id
    if eid in st["resolved"]:
        raise HTTPException(409, "already_answered")

    etype = keys[eid]["type"]
    out = dict(correct=True, correct_answer="", explanation="", xp_gained=0, requeue=False, skipped=False, failed=False)

    if etype == "intro":
        st["resolved"].append(eid)
    elif body.skipped:  # "cannot listen or speak now": no penalty, no XP
        if etype not in L.SKIPPABLE:  # otherwise anyone could skip a whole lesson to farm the streak
            raise HTTPException(400, "not_skippable")
        st["resolved"].append(eid)
        out["skipped"] = True
    else:
        ok, shown, extra = L.check(a.level, eid, body.answer)
        out.update(correct=ok, correct_answer=shown, explanation=keys[eid].get("why", ""))
        if "similarity" in extra:
            out["similarity"] = extra["similarity"]
        first_try = eid not in st["wrong"]
        if first_try:
            a.gradable += 1
        if ok:
            if first_try:
                a.correct_first += 1
                clean = etype != "match" or extra.get("mistakes", 0) == 0
                gain = L.XP_CORRECT if clean else L.XP_CORRECT // 2
                a.combo = a.combo + 1 if clean else 0
                if clean and a.combo % 3 == 0:
                    gain += L.XP_COMBO
            else:
                gain = L.XP_REDEEM
                st["redeemed"].append(eid)
                a.combo = 0
            a.xp += gain
            out["xp_gained"] = gain
            st["resolved"].append(eid)
        else:
            a.hearts -= 1
            a.combo = 0
            if first_try:
                a.wrong_count += 1
                st["wrong"].append(eid)
            out["requeue"] = a.hearts > 0
            if a.hearts <= 0:
                a.status, a.finished_at, out["failed"] = "failed", now(), True
                S.record_activity(db, ctx.user, a.xp, count_streak=False)  # XP is kept, the streak is not extended
                a.xp_awarded = a.xp

    a.state_json = json.dumps(st)
    db.add(a)
    db.commit()
    return {**out, "hearts": a.hearts, "combo": a.combo, "xp": a.xp}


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


def _accuracy(a: LessonAttempt) -> int:
    return round(100 * a.correct_first / a.gradable) if a.gradable else 100


@router.post("/attempt/{attempt_id}/complete")
def complete(attempt_id: str, ctx: Ctx = Depends(require_onboarded), db: Session = Depends(get_session)):
    a = _attempt(db, attempt_id, ctx)
    if a.status == "failed":
        raise HTTPException(409, "attempt_failed")
    perfect = a.wrong_count == 0 and a.gradable > 0
    bonus = L.XP_PERFECT if perfect else 0
    if a.status == "active":
        st = L.load_state(a.state_json)
        if set(st["resolved"]) != set(answer_key(a.level)):
            raise HTTPException(409, "lesson_not_finished")
        a.xp += bonus
        a.status, a.finished_at = "completed", now()
        a.seconds = int((a.finished_at - a.started_at).total_seconds())
        a.xp_awarded = a.xp
        acc = _accuracy(a)
        prog = db.exec(select(UserLevelProgress).where(UserLevelProgress.user_id == ctx.user.id, UserLevelProgress.level == a.level)).first()
        if prog:
            prog.best_accuracy = max(prog.best_accuracy, acc)
            prog.completed_at = now()
        else:
            prog = UserLevelProgress(user_id=ctx.user.id, level=a.level, best_accuracy=acc)
        db.add(prog)
        streak = S.record_activity(db, ctx.user, a.xp)
        db.add(a)
        db.commit()
    else:  # already completed: idempotent, no double XP
        stats = S.get_stats(db, ctx.user.id)
        db.commit()
        streak = {"extended": False, "current": S.effective_streak(stats, S.local_today(ctx.user.timezone)),
                  "longest": stats.streak_longest, "total_xp": stats.total_xp}
    return {
        "xp": a.xp_awarded, "perfect_bonus": bonus, "accuracy": _accuracy(a), "seconds": a.seconds,
        "hearts": a.hearts, "perfect": perfect, "streak": streak, "week": S.week_view(db, ctx.user),
    }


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
        "week": S.week_view(db, ctx.user),
        "levels": {r.level: {"completed": True, "accuracy": r.best_accuracy} for r in rows},
    }
