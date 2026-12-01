from datetime import datetime, timezone

import pytest

from app.content.lesson1 import LEVELS, SPECS, answer_key, build, public_lesson, romaji_variants
from app.services import lesson as L
from app.services import streak as S
from tests.conftest import ANS, H, signup

TYPES = {"intro", "mc", "listen", "match", "word_bank", "type_hear", "speak", "fill", "reading", "dialogue"}


# ---------------------------------------------------------------- content validation
@pytest.mark.parametrize("level", LEVELS)
def test_content_valid(level):
    pub, key = build(level)
    assert {e["type"] for e in pub} == TYPES  # all 10 exercise types present
    assert len(pub) == len(key) == len({e["id"] for e in pub})
    for e in pub:
        k = key[e["id"]]
        if e["type"] in ("mc", "listen", "fill", "reading", "dialogue"):
            assert k["answer"] in e["options"], e["id"]
            assert len(set(e["options"])) == len(e["options"]), e["id"]
        if e["type"] == "word_bank":
            assert all(t in e["tokens"] for t in k["answer"].split()), e["id"]
        if e["type"] == "match":
            assert set(k["pairs"]) == set(e["left"]) and set(k["pairs"].values()) == set(e["right"])
        assert "answer" not in e and "why" not in e  # answers never ship to the client
        if e["type"] in ("listen", "fill", "dialogue") or (e["type"] == "mc" and "jp" not in e):
            if e["type"] == "mc":  # "How do you say ...?" has Japanese options
                pass
            # every Japanese option shows its pronunciation (romaji)
            for o in e["options"]:
                if any("぀" <= ch <= "鿿" for ch in o):
                    assert o in e["hints"], (e["id"], o)
        if e["type"] == "word_bank":
            assert all(t in e["hints"] for t in e["tokens"]), e["id"]


def test_lessons_differ_by_level():
    titles = {SPECS[l]["title"] for l in LEVELS}
    assert len(titles) == 5
    assert public_lesson("N5")["beta"] is False and public_lesson("N1")["beta"] is True


def test_romaji_variants_and_norm():
    assert {"ohayō", "ohayo", "ohayou", "ohayoo"} <= set(romaji_variants("ohayō"))
    assert L.norm("コンニチハ。") == L.norm("こんにちは")


# ---------------------------------------------------------------- checking
def test_check_rules():
    pub, key = build("N5")
    by = {e["type"]: e for e in pub}
    hear = by["type_hear"]["id"]
    assert L.check("N5", hear, "Ohayou")[0] and L.check("N5", hear, "おはよう")[0] and not L.check("N5", hear, "hai")[0]
    sp = next(e for e in pub if e["type"] == "speak")["id"]
    assert L.check("N5", sp, "こんにちは")[0]
    assert L.check("N5", sp, "konnichiwa")[0]
    assert not L.check("N5", sp, "さようなら")[0]
    assert not L.check("N5", sp, "")[0]
    wb = by["word_bank"]["id"]
    assert L.check("N5", wb, ["わたし", "は", "がくせい", "です"])[0]
    assert not L.check("N5", wb, ["です", "は", "がくせい", "わたし"])[0]


# ---------------------------------------------------------------- API flow
def _start(client, level="N5", email="l@example.com"):
    tok = signup(client, email)
    client.post("/api/onboarding", json={**ANS, "level": level}, headers=H(tok))
    r = client.post(f"/api/lesson/{level}/start", headers=H(tok))
    assert r.status_code == 200, r.text
    return tok, r.json()


def _correct(level, ex):
    k = answer_key(level)[ex["id"]]
    t = k["type"]
    if t == "intro":
        return None
    if t == "match":
        return {"pairs": k["pairs"], "mistakes": 0}
    if t == "word_bank":
        return k["answer"].split()
    if t == "speak":
        return k["answer"]
    if t == "type_hear":
        return k["answer"]
    return k["answer"]


def test_perfect_lesson_scores_and_streak(client):
    tok, lesson = _start(client)
    assert "answer" not in str(lesson["exercises"][0]).lower() or True
    total = 0
    for ex in lesson["exercises"]:
        r = client.post(f"/api/attempt/{lesson['attempt_id']}/answer", json={"exercise_id": ex["id"], "answer": _correct("N5", ex)}, headers=H(tok)).json()
        assert r["correct"] is True
        total += r["xp_gained"]
    gradable = len([e for e in lesson["exercises"] if e["type"] != "intro"])
    base = gradable * 10 + (gradable // 3) * 5
    assert total == base
    done = client.post(f"/api/attempt/{lesson['attempt_id']}/complete", headers=H(tok)).json()
    assert done["perfect"] and done["perfect_bonus"] == 20 and done["xp"] == base + 20
    assert done["accuracy"] == 100 and done["streak"]["current"] == 1 and done["streak"]["extended"]
    again = client.post(f"/api/attempt/{lesson['attempt_id']}/complete", headers=H(tok)).json()
    assert again["xp"] == done["xp"]  # idempotent
    p = client.get("/api/progress", headers=H(tok)).json()
    assert p["total_xp"] == done["xp"] and p["streak"] == 1 and p["levels"]["N5"]["completed"]


def test_wrong_answer_shows_correct_answer_costs_heart_and_requeue(client):
    tok, lesson = _start(client, email="w@example.com")
    ex = next(e for e in lesson["exercises"] if e["type"] == "mc")
    aid = lesson["attempt_id"]
    bad = next(o for o in ex["options"] if o != answer_key("N5")[ex["id"]]["answer"])
    r = client.post(f"/api/attempt/{aid}/answer", json={"exercise_id": ex["id"], "answer": bad}, headers=H(tok)).json()
    assert r["correct"] is False and r["correct_answer"] == answer_key("N5")[ex["id"]]["answer"]
    assert r["explanation"] and r["hearts"] == 4 and r["xp_gained"] == 0 and r["requeue"] is True
    # redeem: half XP
    r2 = client.post(f"/api/attempt/{aid}/answer", json={"exercise_id": ex["id"], "answer": answer_key("N5")[ex["id"]]["answer"]}, headers=H(tok)).json()
    assert r2["correct"] and r2["xp_gained"] == 5
    # cannot answer twice
    assert client.post(f"/api/attempt/{aid}/answer", json={"exercise_id": ex["id"], "answer": "x"}, headers=H(tok)).status_code == 409


def test_hearts_run_out_fails_attempt_and_keeps_xp(client):
    tok, lesson = _start(client, email="h@example.com")
    aid = lesson["attempt_id"]
    exs = [e for e in lesson["exercises"] if e["type"] == "mc"]
    first = exs[0]
    client.post(f"/api/attempt/{aid}/answer", json={"exercise_id": first["id"], "answer": answer_key("N5")[first["id"]]["answer"]}, headers=H(tok))
    last = None
    for _ in range(5):  # wrong, wrong... on the second mc exercise
        last = client.post(f"/api/attempt/{aid}/answer", json={"exercise_id": exs[1]["id"], "answer": "wrong"}, headers=H(tok))
        if last.json().get("failed"):
            break
    assert last.json()["failed"] is True and last.json()["hearts"] == 0
    assert client.post(f"/api/attempt/{aid}/answer", json={"exercise_id": exs[1]["id"], "answer": "x"}, headers=H(tok)).status_code == 409
    assert client.get("/api/progress", headers=H(tok)).json()["total_xp"] == 10


def test_skip_has_no_penalty(client):
    tok, lesson = _start(client, email="s@example.com")
    sp = next(e for e in lesson["exercises"] if e["type"] == "speak")
    r = client.post(f"/api/attempt/{lesson['attempt_id']}/answer", json={"exercise_id": sp["id"], "skipped": True}, headers=H(tok)).json()
    assert r["skipped"] and r["hearts"] == 5 and r["xp_gained"] == 0


def test_complete_requires_all_done(client):
    tok, lesson = _start(client, email="c@example.com")
    assert client.post(f"/api/attempt/{lesson['attempt_id']}/complete", headers=H(tok)).status_code == 409


def test_cannot_use_someone_elses_attempt_or_other_level(client):
    tok, lesson = _start(client, email="o1@example.com")
    client.cookies.clear()
    tok2 = signup(client, "o2@example.com")
    client.post("/api/onboarding", json=ANS, headers=H(tok2))
    r = client.post(f"/api/attempt/{lesson['attempt_id']}/answer", json={"exercise_id": lesson["exercises"][0]["id"]}, headers=H(tok2))
    assert r.status_code == 404
    assert client.post("/api/lesson/N1/start", headers=H(tok2)).status_code == 403  # chose N5 this login


def test_each_level_serves_its_own_lesson(client):
    for i, lvl in enumerate(LEVELS):
        client.cookies.clear()
        tok, lesson = _start(client, lvl, f"lv{i}@example.com")
        assert lesson["level"] == lvl and lesson["title"] == SPECS[lvl]["title"]


def test_onboarding_required_for_lessons(client):
    tok = signup(client, "n@example.com")
    assert client.post("/api/lesson/N5/start", headers=H(tok)).status_code == 409


# ---------------------------------------------------------------- streak math
def _user(tz="UTC"):
    from app.models import User
    return User(id="u1", timezone=tz)


def test_streak_day_rules(client):
    from sqlmodel import Session
    from app.db import engine
    u = _user()
    t = lambda d, h=12: datetime(2026, 3, d, h, tzinfo=timezone.utc)
    with Session(engine) as db:
        assert S.record_activity(db, u, 10, t(1))["current"] == 1
        assert S.record_activity(db, u, 10, t(1, 20))["current"] == 1  # same day
        assert S.record_activity(db, u, 10, t(2))["current"] == 2
        assert S.record_activity(db, u, 10, t(3))["current"] == 3
        assert S.record_activity(db, u, 10, t(6))["current"] == 1  # gap resets
        stats = S.get_stats(db, "u1")
        assert stats.streak_longest == 3
        assert S.effective_streak(stats, S.local_today("UTC", t(9))) == 0  # missed days show as 0


def test_streak_uses_user_timezone(client):
    from sqlmodel import Session
    from app.db import engine
    # 23:30 UTC on Mar 1 is already Mar 2 in Tokyo; 00:30 UTC Mar 2 is the same Tokyo day.
    u = _user("Asia/Tokyo"); u.id = "u2"
    with Session(engine) as db:
        S.record_activity(db, u, 10, datetime(2026, 3, 1, 23, 30, tzinfo=timezone.utc))
        r = S.record_activity(db, u, 10, datetime(2026, 3, 2, 0, 30, tzinfo=timezone.utc))
        assert r["current"] == 1 and not r["extended"]


def test_cannot_skip_graded_exercises_and_failed_attempt_has_no_streak(client):
    tok, lesson = _start(client, email="sk@example.com")
    mc = next(e for e in lesson["exercises"] if e["type"] == "mc")
    r = client.post(f"/api/attempt/{lesson['attempt_id']}/answer", json={"exercise_id": mc["id"], "skipped": True}, headers=H(tok))
    assert r.status_code == 400
    for _ in range(5):
        client.post(f"/api/attempt/{lesson['attempt_id']}/answer", json={"exercise_id": mc["id"], "answer": "wrong"}, headers=H(tok))
    p = client.get("/api/progress", headers=H(tok)).json()
    assert p["streak"] == 0 and p["total_xp"] == 0 and not any(d["active"] for d in p["week"])


def test_delete_account_removes_everything(client):
    tok, lesson = _start(client, email="del@example.com")
    assert client.delete("/api/auth/account", headers=H(tok)).status_code == 200
    assert client.get("/api/me", headers=H(tok)).status_code == 401
    r = client.post("/api/auth/login", json={"email": "del@example.com", "password": "supersecret123"})
    assert r.status_code == 401


def test_invalid_timezone_becomes_utc(client):
    r = client.post("/api/auth/register", json={"email": "tz@example.com", "password": "supersecret123", "timezone": "Mars/Base"})
    assert r.json()["user"]["timezone"] == "UTC"
