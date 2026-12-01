from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Response

from ..deps import Ctx, get_ctx, rate_limit
from ..services import tts as T

router = APIRouter(prefix="/api", tags=["tts"])


@router.get("/tts", dependencies=[Depends(rate_limit("tts", 90, 60))])
async def speak(text: str = Query(min_length=1, max_length=T.MAX_CHARS), slow: bool = False, ctx: Ctx = Depends(get_ctx)):
    text = text.strip()
    if not T.valid_text(text):
        raise HTTPException(400, "unsupported_text")
    try:
        audio = await T.synthesize(text, slow)
    except T.TTSUnavailable:
        raise HTTPException(503, "tts_unavailable")
    # the same word always gives the same audio, so the browser may keep it (private: it needs a login)
    return Response(audio, media_type="audio/mpeg", headers={"Cache-Control": "private, max-age=86400"})
