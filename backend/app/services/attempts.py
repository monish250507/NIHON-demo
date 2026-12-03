"""Scoring for one lesson attempt. Used by the live endpoints and by offline sync (same rules, same code)."""
from __future__ import annotations

import json
import threading
import weakref
from contextlib import contextmanager
from datetime import datetime
from typing import Any, Dict, Optional

from sqlmodel import Session, select

from ..content.lesson1 import answer_key
from ..core.security import now
from ..models import LessonAttempt, User, UserLevelProgress
from . import lesson as L
from . import streak as S


class _Slot:
    __slots__ = ("lock", "__weakref__")

    def __init__(self) -> None:
        self.lock = threading.Lock()


_slots: "weakref.WeakValueDictionary[str, _Slot]" = weakref.WeakValueDictionary()
_guard = threading.Lock()


@contextmanager
def attempt_lock(key: str):
    """One request at a time per attempt (or per sync), so two quick requests cannot both count the same answer.

    Load the attempt *inside* the lock; a copy read before the lock may already be out of date.
    """
    with _guard:
        slot = _slots.get(key)
        if slot is None:
            slot = _Slot()
            _slots[key] = slot
    with slot.lock:
        yield


class AnswerError(Exception):
    def __init__(self, code: str, status: int = 400):
        super().__init__(code)
        self.code, self.status = code, status


def accuracy(a: LessonAttempt) -> int:
    return round(100 * a.correct_first / a.gradable) if a.gradable else 100


def apply_answer(db: Session, user: User, a: LessonAttempt, eid: str, answer: Any, skipped: bool) -> Dict[str, Any]:
    """Score one answer, mutating the attempt. Raises AnswerError for unusable input."""
    if a.status != "active":
        raise AnswerError("attempt_finished", 409)
    keys = answer_key(a.level)
    if eid not in keys:
        raise AnswerError("unknown_exercise", 404)
    st = L.load_state(a.state_json)
    if eid in st["resolved"]:
        raise AnswerError("already_answered", 409)

    etype = keys[eid]["type"]
    out: Dict[str, Any] = dict(correct=True, correct_answer="", explanation="", xp_gained=0, requeue=False, skipped=False, failed=False)

    if etype == "intro":
        st["resolved"].append(eid)
    elif skipped:  # "cannot listen or speak now": no penalty, no XP
        if etype not in L.SKIPPABLE:  # otherwise anyone could skip a whole lesson to farm the streak
            raise AnswerError("not_skippable", 400)
        st["resolved"].append(eid)
        out["skipped"] = True
    else:
        ok, shown, extra = L.check(a.level, eid, answer)
        out.update(correct=ok, correct_answer=shown, explanation=keys[eid].get("why", ""))
        if "similarity" in extra:
            out["similarity"] = extra["similarity"]
        first_try = eid not in st["wrong"]
        if first_try:
            a.gradable += 1
        if ok:
            if first_try:
                a.correct_first += 1
                # matching pairs: wrong taps are free in the UI and the phone's "mistakes" count cannot be checked, so it is ignored
                gain = L.XP_CORRECT
                a.combo += 1
                if a.combo % 3 == 0:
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
                S.record_activity(db, user, a.xp, count_streak=False)  # XP is kept, the streak is not extended
                a.xp_awarded = a.xp
    a.state_json = json.dumps(st)
    db.add(a)
    return {**out, "hearts": a.hearts, "combo": a.combo, "xp": a.xp}


def finalize(db: Session, user: User, a: LessonAttempt, finished_at: Optional[datetime] = None) -> Dict[str, Any]:
    """Complete a fully answered attempt (perfect bonus, progress, streak). `finished_at` is UTC; defaults to now."""
    st = L.load_state(a.state_json)
    if set(st["resolved"]) != set(answer_key(a.level)):
        raise AnswerError("lesson_not_finished", 409)
    perfect = a.wrong_count == 0 and a.gradable > 0
    bonus = L.XP_PERFECT if perfect else 0
    a.xp += bonus
    a.status, a.finished_at = "completed", now()
    a.seconds = int((a.finished_at - a.started_at).total_seconds()) if a.seconds == 0 else a.seconds
    a.xp_awarded = a.xp
    acc = accuracy(a)
    prog = db.exec(select(UserLevelProgress).where(UserLevelProgress.user_id == user.id, UserLevelProgress.level == a.level)).first()
    if prog:
        prog.best_accuracy = max(prog.best_accuracy, acc)
        prog.completed_at = now()
    else:
        prog = UserLevelProgress(user_id=user.id, level=a.level, best_accuracy=acc)
    db.add(prog)
    streak = S.record_activity(db, user, a.xp, now_utc=finished_at)
    db.add(a)
    return {"perfect": perfect, "perfect_bonus": bonus, "streak": streak}


def summary(db: Session, user: User, a: LessonAttempt, extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    stats = S.get_stats(db, user.id)
    today = S.local_today(user.timezone)
    perfect = a.status == "completed" and a.wrong_count == 0 and a.gradable > 0
    base = {
        "status": a.status, "xp": a.xp_awarded, "accuracy": accuracy(a), "seconds": a.seconds, "hearts": a.hearts,
        "perfect": perfect, "perfect_bonus": L.XP_PERFECT if perfect else 0,
        "streak": {"extended": False, "current": S.effective_streak(stats, today), "longest": stats.streak_longest, "total_xp": stats.total_xp},
        "week": S.week_view(db, user),
    }
    if extra:
        base.update(extra)
    return base
