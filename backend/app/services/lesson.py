"""Server-side answer checking and the point system (plan.md section 4)."""
from __future__ import annotations

import difflib
import json
import re
import unicodedata
from typing import Any, Dict, Tuple

from ..content.lesson1 import answer_key

XP_CORRECT = 10
XP_COMBO = 5      # every 3rd correct answer in a row
XP_REDEEM = 5     # a requeued question answered correctly
XP_PERFECT = 20   # lesson finished with no wrong answers
MAX_HEARTS = 5
SKIPPABLE = {"listen", "type_hear", "speak"}  # the "can't listen / speak now" buttons
SPEAK_PASS = 0.75

_PUNCT = re.compile(r"[\s。、，．,.!?！？'’\"「」『』・~〜\-]+")


def norm(s: Any) -> str:
    s = unicodedata.normalize("NFKC", str(s)).lower()
    out = []
    for ch in s:  # katakana -> hiragana so "コンニチハ" equals "こんにちは"
        o = ord(ch)
        out.append(chr(o - 0x60) if 0x30A1 <= o <= 0x30F6 else ch)
    return _PUNCT.sub("", "".join(out))


def check(level: str, exercise_id: str, answer: Any) -> Tuple[bool, str, Dict[str, Any]]:
    """Return (correct, correct_answer_for_display, extra). Raises KeyError for unknown ids."""
    k = answer_key(level)[exercise_id]
    t = k["type"]
    extra: Dict[str, Any] = {}
    if t == "intro":
        return True, "", extra
    if t in ("mc", "listen", "fill", "reading", "dialogue"):
        return norm(answer) == norm(k["answer"]), k["answer"], extra
    if t == "word_bank":
        toks = answer if isinstance(answer, list) else str(answer).split()
        return norm("".join(str(x) for x in toks)) == norm(k["answer"]), k["answer"], extra
    if t == "type_hear":
        return norm(answer) in {norm(a) for a in k["accept"]}, k["answer"], extra
    if t == "speak":
        said = norm(answer)
        best = max((difflib.SequenceMatcher(None, said, norm(x)).ratio() for x in k["targets"]), default=0.0)
        extra["similarity"] = round(best, 2)
        return best >= SPEAK_PASS and bool(said), k["answer"], extra
    if t == "match":
        pairs = answer.get("pairs") if isinstance(answer, dict) else None
        ok = pairs == k["pairs"]  # the client must send the board it finished with
        extra["mistakes"] = int(answer.get("mistakes", 0)) if isinstance(answer, dict) else 0
        return ok, "", extra
    return False, "", extra


def load_state(raw: str) -> Dict[str, list]:
    s = json.loads(raw or "{}")
    return {"resolved": s.get("resolved", []), "wrong": s.get("wrong", []), "redeemed": s.get("redeemed", [])}
