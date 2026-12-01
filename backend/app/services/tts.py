"""Server-side Japanese text-to-speech with a disk cache.

Providers, tried in order:
  1. Google Cloud TTS   (only if GOOGLE_TTS_API_KEY is set; free tier needs a billing account)
  2. edge-tts           (free, no key; Microsoft Edge's online voices, an unofficial client)
If both fail the API returns 503 and the browser falls back to its own speech synthesis.
"""
from __future__ import annotations

import base64
import hashlib
import logging
import re
from pathlib import Path
from typing import Optional

import httpx

from ..core.config import BASE_DIR, settings

log = logging.getLogger("nihon.tts")
CACHE_DIR = BASE_DIR / "tts_cache"
EDGE_VOICE = "ja-JP-NanamiNeural"
GOOGLE_VOICE = "ja-JP-Neural2-B"
MAX_CHARS = 60

# Only Japanese text: this endpoint must not become a free general-purpose TTS proxy.
_ALLOWED = re.compile(r"^[぀-ヿ㐀-鿿ｦ-ﾟ0-9０-９\s、。！？「」『』・ー〜…,.!?]+$")


class TTSUnavailable(Exception):
    pass


def valid_text(text: str) -> bool:
    return 0 < len(text) <= MAX_CHARS and bool(_ALLOWED.match(text)) and bool(re.search(r"[぀-ヿ㐀-鿿]", text))


def _path(text: str, slow: bool) -> Path:
    key = hashlib.sha256(f"{text}|{int(slow)}|{EDGE_VOICE}".encode()).hexdigest()[:40]
    return CACHE_DIR / f"{key}.mp3"


async def _edge(text: str, slow: bool) -> bytes:
    import edge_tts  # imported lazily so the app still starts if the package is missing

    comm = edge_tts.Communicate(text, EDGE_VOICE, rate="-35%" if slow else "-10%")
    out = b""
    async for chunk in comm.stream():
        if chunk["type"] == "audio":
            out += chunk["data"]
    if not out:
        raise TTSUnavailable("empty_audio")
    return out


async def _google(text: str, slow: bool) -> bytes:
    async with httpx.AsyncClient(timeout=10) as c:
        r = await c.post(
            "https://texttospeech.googleapis.com/v1/text:synthesize",
            params={"key": settings.google_tts_api_key},
            json={
                "input": {"text": text},
                "voice": {"languageCode": "ja-JP", "name": GOOGLE_VOICE},
                "audioConfig": {"audioEncoding": "MP3", "speakingRate": 0.65 if slow else 0.9},
            },
        )
    r.raise_for_status()
    return base64.b64decode(r.json()["audioContent"])


async def synthesize(text: str, slow: bool = False) -> bytes:
    """Return mp3 bytes, from the disk cache when possible. Raises TTSUnavailable."""
    p = _path(text, slow)
    try:
        if p.exists():
            return p.read_bytes()
    except OSError:
        pass
    providers = ([_google] if settings.google_tts_api_key else []) + [_edge]
    audio: Optional[bytes] = None
    for fn in providers:
        try:
            audio = await fn(text, slow)
            break
        except Exception as e:  # noqa: BLE001 - try the next provider
            log.warning("tts provider=%s failed err=%s", fn.__name__, type(e).__name__)
    if not audio:
        raise TTSUnavailable("all_providers_failed")
    try:
        CACHE_DIR.mkdir(exist_ok=True)
        p.write_bytes(audio)
    except OSError:
        pass
    return audio
