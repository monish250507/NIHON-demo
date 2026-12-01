from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List
from zoneinfo import ZoneInfo

from sqlmodel import Session, select

from ..models import ActivityDay, User, UserStats


def local_today(tz_name: str, now_utc: datetime = None) -> date:
    now_utc = now_utc or datetime.now(timezone.utc)
    try:
        tz = ZoneInfo(tz_name)
    except Exception:  # unknown or missing tz data: fall back to UTC
        tz = timezone.utc
    return now_utc.astimezone(tz).date()


def get_stats(db: Session, user_id: str) -> UserStats:
    s = db.get(UserStats, user_id)
    if not s:
        s = UserStats(user_id=user_id)
        db.add(s)
        db.flush()
    return s


def effective_streak(s: UserStats, today: date) -> int:
    """Streak as the user should see it today: a missed day shows as 0 without any cron job."""
    if not s.last_active_date:
        return 0
    gap = (today - date.fromisoformat(s.last_active_date)).days
    return s.streak_current if gap <= 1 else 0


def record_activity(db: Session, user: User, xp: int, now_utc: datetime = None, count_streak: bool = True) -> Dict[str, Any]:
    """Add XP and (only when a lesson was actually completed) extend the streak."""
    today = local_today(user.timezone, now_utc)
    s = get_stats(db, user.id)
    if not count_streak:  # e.g. a failed attempt keeps its XP but is not a practised day
        s.total_xp += xp
        db.add(s)
        return {"extended": False, "current": effective_streak(s, today), "longest": s.streak_longest, "total_xp": s.total_xp}
    if s.last_active_date:
        gap = (today - date.fromisoformat(s.last_active_date)).days
    else:
        gap = None
    extended = False
    if gap is None or gap >= 2:
        s.streak_current, extended = 1, True
    elif gap == 1:
        s.streak_current, extended = s.streak_current + 1, True
    # gap == 0 (same day) or negative (timezone moved back): unchanged
    s.streak_longest = max(s.streak_longest, s.streak_current)
    if gap is None or gap >= 0:
        s.last_active_date = today.isoformat()
    s.total_xp += xp
    day = db.exec(select(ActivityDay).where(ActivityDay.user_id == user.id, ActivityDay.day == today.isoformat())).first()
    if day:
        day.xp += xp
    else:
        day = ActivityDay(user_id=user.id, day=today.isoformat(), xp=xp)
    db.add(day)
    db.add(s)
    return {"extended": extended, "current": s.streak_current, "longest": s.streak_longest, "total_xp": s.total_xp}


def week_view(db: Session, user: User, now_utc: datetime = None) -> List[Dict[str, Any]]:
    """Last 7 local days, oldest first, each marked active or not."""
    today = local_today(user.timezone, now_utc)
    days = [(today - timedelta(days=i)) for i in range(6, -1, -1)]
    rows = db.exec(select(ActivityDay).where(ActivityDay.user_id == user.id, ActivityDay.day.in_([d.isoformat() for d in days]))).all()
    active = {r.day for r in rows}
    return [{"date": d.isoformat(), "label": d.strftime("%a")[0], "active": d.isoformat() in active, "today": d == today} for d in days]
