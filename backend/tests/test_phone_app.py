"""The Android app: download route, no fake pages, matching XP, locking and housekeeping."""
import threading
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app import main
from app.api import phone
from app.content.lesson1 import answer_key
from app.core.security import now
from app.db import engine
from app.models import AuthSession, LessonAttempt, User
from app.services import attempts as A
from app.services.accounts import cleanup
from tests.conftest import ANS, H, signup


def local_client():
    """A client that looks like this computer (the default test client is neither local nor on the Wi-Fi)."""
    return TestClient(main.app, base_url="http://localhost:8000", client=("127.0.0.1", 50000))


@pytest.fixture()
def fake_apk(tmp_path, monkeypatch):
    f = tmp_path / "nihon.apk"
    f.write_bytes(b"PK\x03\x04" + b"x" * 5000)
    monkeypatch.setattr(phone, "APK", f)
    return f


def test_apk_is_served_as_a_download_to_this_computer_only(client, fake_apk):
    assert client.get("/download/nihon.apk").status_code == 403  # an outside address gets nothing
    with local_client() as lc:
        r = lc.get("/download/nihon.apk")
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/vnd.android.package-archive"
    assert "attachment" in r.headers["content-disposition"] and "NIHON.apk" in r.headers["content-disposition"]
    assert r.content == fake_apk.read_bytes()  # the real file, not a web page


def test_missing_apk_is_a_real_404(client, monkeypatch, tmp_path):
    monkeypatch.setattr(phone, "APK", tmp_path / "nope.apk")
    with local_client() as lc:
        r = lc.get("/download/nihon.apk")
    assert r.status_code == 404 and "text/html" not in r.headers["content-type"]


@pytest.mark.skipif(not main._DIST.exists(), reason="frontend not built")
def test_missing_files_do_not_come_back_as_the_web_page(client):
    for path in ("/nothing.apk", "/assets/missing.js", "/icon-999.png"):
        r = client.get(path)
        assert r.status_code == 404 and "<!doctype html>" not in r.text.lower()
    assert "text/html" in client.get("/some/client/route").headers["content-type"]  # real app routes still work


def test_phone_page_offers_the_apk_with_a_qr_code(client, fake_apk):
    with local_client() as lc:
        html = lc.get("/phone").text
    assert "/download/nihon.apk" in html and "<svg" in html and "NIHON.apk" in html


def test_phone_page_explains_when_the_apk_is_missing(client, monkeypatch, tmp_path):
    monkeypatch.setattr(phone, "APK", tmp_path / "nope.apk")
    with local_client() as lc:
        assert "build_apk.ps1" in lc.get("/phone").text


def test_matching_pairs_ignores_the_phones_mistake_count(client):
    tok = signup(client)
    client.post("/api/onboarding", json=ANS, headers=H(tok))
    lesson = client.post("/api/lesson/N5/start", headers=H(tok)).json()
    m = next(e for e in lesson["exercises"] if e["type"] == "match")
    ans = {"pairs": answer_key("N5")[m["id"]]["pairs"], "mistakes": 99}
    r = client.post(f"/api/attempt/{lesson['attempt_id']}/answer", json={"exercise_id": m["id"], "answer": ans}, headers=H(tok)).json()
    assert r["correct"] and r["xp_gained"] == 10  # a made-up "99 mistakes" can neither raise nor lower the reward


def test_two_quick_answers_count_once(client):
    tok = signup(client, "race@example.com")
    client.post("/api/onboarding", json=ANS, headers=H(tok))
    lesson = client.post("/api/lesson/N5/start", headers=H(tok)).json()
    ex = next(e for e in lesson["exercises"] if e["type"] == "mc")
    attempt_id = lesson["attempt_id"]
    with Session(engine) as probe:
        user = probe.exec(select(User)).first()
    outcomes = []

    def submit():
        with Session(engine) as db:  # each request has its own session, like the real server
            with A.attempt_lock(attempt_id):
                a = db.get(LessonAttempt, attempt_id)
                try:
                    out = A.apply_answer(db, user, a, ex["id"], answer_key("N5")[ex["id"]]["answer"], False)
                    db.commit()
                    outcomes.append(("ok", out["xp_gained"]))
                except A.AnswerError as e:
                    outcomes.append((e.code, 0))

    threads = [threading.Thread(target=submit) for _ in range(8)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(o[0] for o in outcomes) == ["already_answered"] * 7 + ["ok"]
    with Session(engine) as db:
        assert db.get(LessonAttempt, attempt_id).xp == 10


def test_cleanup_removes_only_stale_data(client):
    with Session(engine) as db:
        old_guest = User(is_guest=True, created_at=now() - timedelta(days=60))
        busy_guest = User(is_guest=True, created_at=now() - timedelta(days=60))
        new_guest = User(is_guest=True)
        member = User(email="keep@example.com", created_at=now() - timedelta(days=90))
        db.add_all([old_guest, busy_guest, new_guest, member])
        db.flush()
        db.add(AuthSession(user_id=busy_guest.id, created_at=now() - timedelta(days=2)))  # used recently
        old_attempt = LessonAttempt(user_id=member.id, level="N5", started_at=now() - timedelta(days=3))
        fresh_attempt = LessonAttempt(user_id=member.id, level="N5")
        done_attempt = LessonAttempt(user_id=member.id, level="N5", status="completed", started_at=now() - timedelta(days=9))
        db.add_all([old_attempt, fresh_attempt, done_attempt])
        db.commit()
        ids = dict(old=old_guest.id, busy=busy_guest.id, new=new_guest.id, member=member.id,
                   a_old=old_attempt.id, a_fresh=fresh_attempt.id, a_done=done_attempt.id)
        out = cleanup(db)
    assert out == {"attempts": 1, "guests": 1}
    with Session(engine) as db:
        assert db.get(User, ids["old"]) is None
        assert all(db.get(User, ids[k]) for k in ("busy", "new", "member"))  # members are never auto-deleted
        assert db.get(LessonAttempt, ids["a_old"]) is None
        assert db.get(LessonAttempt, ids["a_fresh"]) and db.get(LessonAttempt, ids["a_done"])  # finished lessons are history


def test_phone_page_warns_when_the_wifi_address_changed(client, fake_apk, monkeypatch):
    monkeypatch.setattr(phone, "lan_ips", lambda: ["192.168.1.8"])
    fake_apk.with_name("server.txt").write_text("http://192.168.1.6:8000", encoding="ascii")
    with local_client() as lc:
        html = lc.get("/phone").text
    assert "Heads up" in html and "192.168.1.6" in html and "192.168.1.8" in html and "Change" in html


def test_phone_page_has_no_warning_when_the_address_matches(client, fake_apk, monkeypatch):
    monkeypatch.setattr(phone, "lan_ips", lambda: ["192.168.1.8"])
    fake_apk.with_name("server.txt").write_text("http://192.168.1.8:8000", encoding="ascii")
    with local_client() as lc:
        html = lc.get("/phone").text
    assert "Heads up" not in html
