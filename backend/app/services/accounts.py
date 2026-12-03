"""Removing accounts and old data."""
from __future__ import annotations

import logging
from datetime import timedelta

from sqlmodel import Session, select

from ..core.security import now
from ..models import (ActivityDay, AuthSession, ChatMessage, LearningPlan, LessonAttempt, OnboardingAnswer,
                      RefreshToken, User, UserLevelProgress, UserStats)

log = logging.getLogger("nihon.cleanup")
_PER_USER = (RefreshToken, OnboardingAnswer, LearningPlan, LessonAttempt, UserLevelProgress, ActivityDay, ChatMessage, AuthSession)


def purge_user(db: Session, user_id: str) -> None:
    """Delete a user and everything stored about them (the caller commits)."""
    for model in _PER_USER:
        for row in db.exec(select(model).where(model.user_id == user_id)).all():
            db.delete(row)
    stats = db.get(UserStats, user_id)
    if stats:
        db.delete(stats)
    user = db.get(User, user_id)
    if user:
        db.delete(user)


def cleanup(db: Session, attempt_days: int = 1, guest_days: int = 30) -> dict:
    """Startup housekeeping: abandoned unfinished lessons, and guest accounts nobody has used for a month."""
    n = now()
    stale = db.exec(select(LessonAttempt).where(LessonAttempt.status == "active", LessonAttempt.started_at < n - timedelta(days=attempt_days))).all()
    for a in stale:
        db.delete(a)
    removed_guests = 0
    for u in db.exec(select(User).where(User.is_guest == True, User.created_at < n - timedelta(days=guest_days))).all():  # noqa: E712
        last = db.exec(select(AuthSession).where(AuthSession.user_id == u.id).order_by(AuthSession.created_at.desc())).first()
        if last is None or last.created_at < n - timedelta(days=guest_days):
            purge_user(db, u.id)
            removed_guests += 1
    db.commit()
    out = {"attempts": len(stale), "guests": removed_guests}
    if stale or removed_guests:
        log.info("cleanup removed %s", out)
    return out
