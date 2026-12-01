from __future__ import annotations

import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from ..core.security import now
from ..db import get_session
from ..deps import Ctx, get_ctx, rate_limit
from ..models import LearningPlan, OnboardingAnswer
from ..services.plan import Answers, generate_plan
from .auth import user_public

router = APIRouter(prefix="/api", tags=["onboarding"])


@router.get("/me")
def me(ctx: Ctx = Depends(get_ctx)):
    return {
        "user": user_public(ctx.user),
        "onboarded": ctx.auth.onboarded_at is not None,
        "level": ctx.auth.level,
    }


@router.get("/onboarding/defaults")
def defaults(ctx: Ctx = Depends(get_ctx), db: Session = Depends(get_session)):
    """Previous answers (from an earlier login) offered as defaults. The user must still confirm."""
    row = db.exec(
        select(OnboardingAnswer)
        .where(OnboardingAnswer.user_id == ctx.user.id)
        .order_by(OnboardingAnswer.created_at.desc())
    ).first()
    if not row:
        return {"defaults": None}
    return {
        "defaults": {
            "level": row.level,
            "reason": row.reason,
            "experience": row.experience,
            "weak_area": row.weak_area,
            "daily_minutes": row.daily_minutes,
            "style": row.style,
        }
    }


@router.post("/onboarding", dependencies=[Depends(rate_limit("onboarding", 20, 3600))])
def onboard(body: Answers, ctx: Ctx = Depends(get_ctx), db: Session = Depends(get_session)):
    result = generate_plan(body, ctx.user.id)
    db.add(
        OnboardingAnswer(
            user_id=ctx.user.id,
            session_id=ctx.auth.id,
            level=body.level,
            reason=body.reason,
            experience=body.experience,
            weak_area=body.weak_area,
            daily_minutes=body.daily_minutes,
            style=body.style,
            answer_hash=body.hash(),
        )
    )
    db.add(
        LearningPlan(
            user_id=ctx.user.id,
            session_id=ctx.auth.id,
            level=body.level,
            plan_json=json.dumps(result["plan"], ensure_ascii=False),
            source=result["source"],
        )
    )
    ctx.auth.onboarded_at = now()
    ctx.auth.level = body.level
    ctx.user.active_level = body.level
    db.add(ctx.auth)
    db.add(ctx.user)
    db.commit()
    return {"plan": result["plan"], "source": result["source"], "level": body.level}


@router.get("/plan")
def get_plan(ctx: Ctx = Depends(get_ctx), db: Session = Depends(get_session)):
    if ctx.auth.onboarded_at is None:
        raise HTTPException(409, "onboarding_required")
    row: Optional[LearningPlan] = db.exec(
        select(LearningPlan)
        .where(LearningPlan.session_id == ctx.auth.id)
        .order_by(LearningPlan.created_at.desc())
    ).first()
    if not row:
        raise HTTPException(404, "no_plan")
    return {"plan": json.loads(row.plan_json), "source": row.source, "level": row.level}
