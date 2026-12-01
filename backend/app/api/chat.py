from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlmodel import Session, select

from ..core.cache import cache
from ..core.config import settings
from ..db import get_session
from ..deps import Ctx, rate_limit, require_onboarded
from ..models import ChatMessage
from ..services import chat as C

router = APIRouter(prefix="/api/chat", tags=["chat"])


class ChatIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str = Field(min_length=1, max_length=C.MAX_LEN)


def _recent(db: Session, ctx: Ctx, n: int):
    rows = db.exec(
        select(ChatMessage).where(ChatMessage.session_id == ctx.auth.id).order_by(ChatMessage.created_at.desc())
    ).all()[:n]
    return list(reversed(rows))


@router.post("", dependencies=[Depends(rate_limit("chat", settings.chat_per_min, 60))])
def chat(body: ChatIn, ctx: Ctx = Depends(require_onboarded), db: Session = Depends(get_session)):
    if cache.incr_window(f"rl:chatday:{ctx.user.id}", 86400) > settings.chat_per_day:
        raise HTTPException(429, "daily_limit")
    # level comes from the server-side session, never from the request body
    history = [{"role": m.role, "content": m.content} for m in _recent(db, ctx, 10)]
    result = C.respond(body.message, ctx.auth.level or "N5", history)
    reply = result["reply"]
    if result["source"] not in ("blocked", "crisis"):  # hostile or sensitive text is not stored
        db.add(ChatMessage(user_id=ctx.user.id, session_id=ctx.auth.id, role="user", content=C.sanitize(body.message)))
        db.add(ChatMessage(user_id=ctx.user.id, session_id=ctx.auth.id, role="assistant", content=reply["reply"]))
        db.commit()
    return {"reply": reply, "source": result["source"]}


@router.get("/history")
def history(ctx: Ctx = Depends(require_onboarded), db: Session = Depends(get_session)):
    return {"messages": [{"role": m.role, "content": m.content} for m in _recent(db, ctx, 30)]}
