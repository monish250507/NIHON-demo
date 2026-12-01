from __future__ import annotations

import json
import logging
import time
from typing import Any, Dict, List, Optional

import httpx

from ..core.config import settings

log = logging.getLogger("nihon.llm")


class LLMUnavailable(Exception):
    pass


class _Breaker:
    """Opens after 3 consecutive failures for 60s so a dead provider doesn't stall users."""

    def __init__(self) -> None:
        self.fails = 0
        self.open_until = 0.0

    def allow(self) -> bool:
        return time.time() >= self.open_until

    def ok(self) -> None:
        self.fails = 0

    def fail(self) -> None:
        self.fails += 1
        if self.fails >= 3:
            self.open_until = time.time() + 60
            self.fails = 0


breaker = _Breaker()


def available() -> bool:
    return bool(settings.openrouter_api_key) and breaker.allow()


def _post(payload: Dict[str, Any]) -> httpx.Response:
    return httpx.post(
        settings.openrouter_base_url + "/chat/completions",
        headers={"Authorization": f"Bearer {settings.openrouter_api_key}", "X-Title": "NIHON"},
        json=payload,
        timeout=settings.llm_timeout_s,
    )


def chat_json(
    system: str,
    user: str,
    *,
    history: Optional[List[Dict[str, str]]] = None,
    max_tokens: int = 500,
    temperature: float = 0.4,
    purpose: str = "llm",
) -> Dict[str, Any]:
    """Call OpenRouter and return the parsed JSON object the model produced.

    Raises LLMUnavailable on any transport, auth, timeout or parse problem.
    """
    if not settings.openrouter_api_key:
        raise LLMUnavailable("no_api_key")
    if not breaker.allow():
        raise LLMUnavailable("circuit_open")
    messages: List[dict] = [{"role": "system", "content": system}, *(history or []), {"role": "user", "content": user}]
    payload: Dict[str, Any] = {
        "model": settings.openrouter_model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "response_format": {"type": "json_object"},
    }
    started = time.time()
    try:
        r = _post(payload)
        if r.status_code in (400, 404, 422):
            # some OpenRouter models do not support response_format; retry once without it
            payload.pop("response_format", None)
            r = _post(payload)
        r.raise_for_status()
        body = r.json()
        text = body["choices"][0]["message"]["content"]
        data = json.loads(_strip_fence(text))
        if not isinstance(data, dict):
            raise ValueError("not an object")
        breaker.ok()
        usage = body.get("usage") or {}
        log.info("llm_call purpose=%s ms=%d in=%s out=%s", purpose, int((time.time() - started) * 1000),
                 usage.get("prompt_tokens"), usage.get("completion_tokens"))
        return data
    except Exception as e:  # noqa: BLE001 - every failure means "use the fallback"
        breaker.fail()
        log.warning("llm_fail purpose=%s err=%s", purpose, type(e).__name__)
        raise LLMUnavailable(type(e).__name__) from e


def _strip_fence(t: str) -> str:
    t = t.strip()
    if t.startswith("```"):
        t = t.strip("`")
        if t.lower().startswith("json"):
            t = t[4:]
    return t.strip()
