from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlmodel import Field, SQLModel

from .core.security import now


def _id() -> str:
    return uuid.uuid4().hex


class User(SQLModel, table=True):
    id: str = Field(default_factory=_id, primary_key=True)
    email: Optional[str] = Field(default=None, index=True, unique=True)
    password_hash: Optional[str] = None
    display_name: str = "Learner"
    is_guest: bool = False
    timezone: str = "UTC"
    active_level: Optional[str] = None
    role: str = "user"
    created_at: datetime = Field(default_factory=now)


class AuthSession(SQLModel, table=True):
    """One per login. Onboarding must be completed again for each new session."""

    id: str = Field(default_factory=_id, primary_key=True)
    user_id: str = Field(index=True, foreign_key="user.id")
    level: Optional[str] = None
    onboarded_at: Optional[datetime] = None
    revoked_at: Optional[datetime] = None  # set on logout / token-reuse; survives server restarts
    created_at: datetime = Field(default_factory=now)


class RefreshToken(SQLModel, table=True):
    id: str = Field(default_factory=_id, primary_key=True)
    user_id: str = Field(index=True)
    session_id: str = Field(index=True)
    family_id: str = Field(index=True)
    token_hash: str = Field(index=True, unique=True)
    expires_at: datetime
    revoked_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=now)


class OnboardingAnswer(SQLModel, table=True):
    id: str = Field(default_factory=_id, primary_key=True)
    user_id: str = Field(index=True)
    session_id: str = Field(index=True)
    level: str
    reason: str
    experience: str
    weak_area: str
    daily_minutes: int
    style: str
    answer_hash: str
    created_at: datetime = Field(default_factory=now)


class LearningPlan(SQLModel, table=True):
    id: str = Field(default_factory=_id, primary_key=True)
    user_id: str = Field(index=True)
    session_id: str = Field(index=True)
    level: str
    plan_json: str
    source: str  # "llm" | "fallback" | "cache"
    created_at: datetime = Field(default_factory=now)


class LessonAttempt(SQLModel, table=True):
    id: str = Field(default_factory=_id, primary_key=True)
    user_id: str = Field(index=True)
    level: str
    hearts: int = 5
    xp: int = 0
    combo: int = 0
    correct_first: int = 0
    wrong_count: int = 0
    gradable: int = 0
    status: str = "active"  # active | completed | failed
    state_json: str = "{}"  # {"resolved":[ids], "wrong":[ids], "redeemed":[ids]}
    seconds: int = 0
    xp_awarded: int = 0
    client_id: Optional[str] = Field(default=None, index=True)  # set for attempts played offline (dedupes retries)
    started_at: datetime = Field(default_factory=now)
    finished_at: Optional[datetime] = None


class UserLevelProgress(SQLModel, table=True):
    id: str = Field(default_factory=_id, primary_key=True)
    user_id: str = Field(index=True)
    level: str
    lesson: int = 1
    status: str = "completed"
    best_accuracy: int = 0
    completed_at: datetime = Field(default_factory=now)


class UserStats(SQLModel, table=True):
    user_id: str = Field(primary_key=True)
    total_xp: int = 0
    streak_current: int = 0
    streak_longest: int = 0
    last_active_date: Optional[str] = None  # YYYY-MM-DD in the user's own timezone


class ActivityDay(SQLModel, table=True):
    id: str = Field(default_factory=_id, primary_key=True)
    user_id: str = Field(index=True)
    day: str  # YYYY-MM-DD in the user's own timezone
    xp: int = 0


class ChatMessage(SQLModel, table=True):
    id: str = Field(default_factory=_id, primary_key=True)
    user_id: str = Field(index=True)
    session_id: str = Field(index=True)
    role: str  # user | assistant
    content: str
    created_at: datetime = Field(default_factory=now)
