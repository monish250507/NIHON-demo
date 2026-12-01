"""Offline pack + sync: the phone plays without a server, the server re-scores everything on sync."""
from datetime import datetime, timedelta, timezone

from tests.conftest import ANS, H, signup


def _setup(client, email="off@example.com", level="N5"):
    tok = signup(client, email)
    client.post("/api/onboarding", json={**ANS, "level": level}, headers=H(tok))
    return tok


def _answers(pack, wrong_first=()):
    """What a phone would log for a lesson: a correct answer for every exercise."""
    out = []
    for ex in pack["exercises"]:
        k = pack["keys"][ex["id"]]
        t = k["type"]
        if t == "intro":
            ans = "ack"
        elif t == "match":
            ans = {"pairs": k["pairs"], "mistakes": 0}
        elif t == "word_bank":
            ans = k["answer"].split()
        else:
            ans = k["answer"]
        if ex["id"] in wrong_first:
            out.append({"exercise_id": ex["id"], "answer": "definitely wrong"})
        out.append({"exercise_id": ex["id"], "answer": ans})
    return out


def _iso(dt):
    return dt.astimezone(timezone.utc).isoformat()


def _attempt(client_id, answers, minutes_ago=5, level="N5"):
    end = datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)
    return {"client_id": client_id, "level": level, "started_at": _iso(end - timedelta(minutes=3)), "finished_at": _iso(end), "answers": answers}


def test_pack_needs_login_and_matching_level(client):
    assert client.get("/api/pack/N5").status_code == 401
    tok = _setup(client)
    assert client.get("/api/pack/N4", headers=H(tok)).status_code == 403
    r = client.get("/api/pack/N5", headers=H(tok))
    assert r.status_code == 200 and r.headers["etag"]
    p = r.json()
    assert p["version"] and len(p["exercises"]) == len(p["keys"]) == 19
    assert all(a["text"] for a in p["audio"])
    assert any(a["slow"] for a in p["audio"])  # the slow-playback clip is included


def test_synced_offline_attempt_matches_online_scoring(client):
    tok = _setup(client)
    pack = client.get("/api/pack/N5", headers=H(tok)).json()
    r = client.post("/api/sync/attempts", json={"attempts": [_attempt("client-aaaa-1111", _answers(pack))]}, headers=H(tok))
    res = r.json()["results"][0]
    assert res["status"] == "completed" and res["perfect"] and res["accuracy"] == 100
    # same total as the live test: 10 XP per gradable answer, +5 combo every 3, +20 perfect
    graded = len([e for e in pack["exercises"] if e["type"] != "intro"])
    assert res["xp"] == graded * 10 + (graded // 3) * 5 + 20
    p = client.get("/api/progress", headers=H(tok)).json()
    assert p["total_xp"] == res["xp"] and p["streak"] == 1 and p["levels"]["N5"]["completed"]


def test_resync_is_idempotent(client):
    tok = _setup(client, "idem@example.com")
    pack = client.get("/api/pack/N5", headers=H(tok)).json()
    body = {"attempts": [_attempt("client-idem-0001", _answers(pack))]}
    first = client.post("/api/sync/attempts", json=body, headers=H(tok)).json()["results"][0]
    second = client.post("/api/sync/attempts", json=body, headers=H(tok)).json()["results"][0]
    assert first["xp"] == second["xp"]
    assert client.get("/api/progress", headers=H(tok)).json()["total_xp"] == first["xp"]  # paid once


def test_wrong_answers_replay_with_penalties(client):
    tok = _setup(client, "wr@example.com")
    pack = client.get("/api/pack/N5", headers=H(tok)).json()
    first_mc = next(e["id"] for e in pack["exercises"] if e["type"] == "mc")
    res = client.post("/api/sync/attempts", json={"attempts": [_attempt("client-wrong-001", _answers(pack, wrong_first={first_mc}))]}, headers=H(tok)).json()["results"][0]
    assert res["status"] == "completed" and not res["perfect"] and res["hearts"] == 4 and res["accuracy"] < 100


def test_five_wrong_answers_fail_the_attempt_without_streak(client):
    tok = _setup(client, "fail@example.com")
    pack = client.get("/api/pack/N5", headers=H(tok)).json()
    mcs = [e["id"] for e in pack["exercises"] if e["type"] == "mc"]
    answers = [{"exercise_id": mcs[0], "answer": pack["keys"][mcs[0]]["answer"]}] + [{"exercise_id": mcs[1], "answer": "nope"}] * 6
    res = client.post("/api/sync/attempts", json={"attempts": [_attempt("client-fail-0001", answers)]}, headers=H(tok)).json()["results"][0]
    assert res["status"] == "failed" and res["hearts"] == 0
    p = client.get("/api/progress", headers=H(tok)).json()
    assert p["streak"] == 0 and p["total_xp"] == 10


def test_tampering_is_rejected_or_ignored(client):
    tok = _setup(client, "cheat@example.com")
    pack = client.get("/api/pack/N5", headers=H(tok)).json()
    good = _answers(pack)
    # a client cannot claim XP: unknown fields are refused
    bad = _attempt("client-cheat-0001", good)
    bad["xp"] = 9999
    assert client.post("/api/sync/attempts", json={"attempts": [bad]}, headers=H(tok)).status_code == 422
    # unknown exercise ids reject the whole attempt and leave nothing behind
    r = client.post("/api/sync/attempts", json={"attempts": [_attempt("client-cheat-0002", [{"exercise_id": "zz-99", "answer": "x"}])]}, headers=H(tok)).json()["results"][0]
    assert r["status"] == "rejected"
    # skipping graded exercises is not allowed
    mc = next(e["id"] for e in pack["exercises"] if e["type"] == "mc")
    r = client.post("/api/sync/attempts", json={"attempts": [_attempt("client-cheat-0003", [{"exercise_id": mc, "skipped": True}])]}, headers=H(tok)).json()["results"][0]
    assert r["status"] == "rejected"
    # an incomplete lesson never counts
    r = client.post("/api/sync/attempts", json={"attempts": [_attempt("client-cheat-0004", good[:6])]}, headers=H(tok)).json()["results"][0]
    assert r["status"] == "rejected" and r["error"] == "lesson_not_finished"
    assert client.get("/api/progress", headers=H(tok)).json()["total_xp"] == 0
    # unknown level
    assert client.post("/api/sync/attempts", json={"attempts": [_attempt("client-cheat-0005", good, level="N9")]}, headers=H(tok)).json()["results"][0]["status"] == "rejected"


def test_old_offline_attempt_counts_for_the_day_it_was_played(client):
    tok = _setup(client, "old@example.com")
    pack = client.get("/api/pack/N5", headers=H(tok)).json()
    two_days = datetime.now(timezone.utc) - timedelta(days=2)
    a = {"client_id": "client-old-00001", "level": "N5", "started_at": _iso(two_days - timedelta(minutes=3)), "finished_at": _iso(two_days), "answers": _answers(pack)}
    client.post("/api/sync/attempts", json={"attempts": [a]}, headers=H(tok))
    p = client.get("/api/progress", headers=H(tok)).json()
    assert sum(d["active"] for d in p["week"]) == 1 and not p["week"][-1]["active"]  # marked on that day, not today
    assert p["streak"] == 0  # two days ago and nothing since: the streak is broken


def test_future_timestamps_are_clamped(client):
    tok = _setup(client, "fut@example.com")
    pack = client.get("/api/pack/N5", headers=H(tok)).json()
    future = datetime.now(timezone.utc) + timedelta(days=30)
    a = {"client_id": "client-fut-00001", "level": "N5", "started_at": _iso(future), "finished_at": _iso(future), "answers": _answers(pack)}
    client.post("/api/sync/attempts", json={"attempts": [a]}, headers=H(tok))
    p = client.get("/api/progress", headers=H(tok)).json()
    assert p["week"][-1]["active"] and p["streak"] == 1  # counted as today, not a month ahead


def test_sync_is_per_user(client):
    t1 = _setup(client, "u1@example.com")
    pack = client.get("/api/pack/N5", headers=H(t1)).json()
    client.cookies.clear()
    t2 = _setup(client, "u2@example.com")
    same_id = _attempt("client-shared-001", _answers(pack))
    client.post("/api/sync/attempts", json={"attempts": [same_id]}, headers=H(t1))
    r = client.post("/api/sync/attempts", json={"attempts": [same_id]}, headers=H(t2)).json()["results"][0]
    assert r["status"] == "completed"  # user 2 is paid for their own attempt, not blocked by user 1's id
    assert client.get("/api/progress", headers=H(t2)).json()["total_xp"] == r["xp"]


def test_sync_requires_login(client):
    assert client.post("/api/sync/attempts", json={"attempts": []}).status_code == 401
