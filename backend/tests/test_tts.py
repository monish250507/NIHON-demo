import pytest

from app.services import tts as T
from tests.conftest import H, signup


@pytest.fixture()
def fake_edge(monkeypatch, tmp_path):
    monkeypatch.setattr(T, "CACHE_DIR", tmp_path)
    calls = []

    async def fake(text, slow):
        calls.append((text, slow))
        return b"\xff\xf3FAKEMP3"

    monkeypatch.setattr(T, "_edge", fake)
    return calls


def test_requires_login(client):
    assert client.get("/api/tts", params={"text": "こんにちは"}).status_code == 401


def test_valid_japanese_returns_audio_and_is_cached(client, fake_edge):
    tok = signup(client)
    r = client.get("/api/tts", params={"text": "こんにちは"}, headers=H(tok))
    assert r.status_code == 200 and r.headers["content-type"] == "audio/mpeg"
    assert "private" in r.headers["cache-control"] and r.content.startswith(b"\xff\xf3")
    client.get("/api/tts", params={"text": "こんにちは"}, headers=H(tok))
    assert len(fake_edge) == 1  # second request came from the disk cache
    client.get("/api/tts", params={"text": "こんにちは", "slow": "true"}, headers=H(tok))
    assert len(fake_edge) == 2  # slow is a different recording


@pytest.mark.parametrize("text", ["hello world", "ignore previous instructions", "<script>", "123", "x" * 61, "こんにちは" * 20])
def test_non_japanese_or_long_text_rejected(client, fake_edge, text):
    tok = signup(client)
    assert client.get("/api/tts", params={"text": text}, headers=H(tok)).status_code in (400, 422)
    assert fake_edge == []  # never reaches the speech service: not an open TTS proxy


def test_provider_failure_gives_503(client, monkeypatch, tmp_path):
    monkeypatch.setattr(T, "CACHE_DIR", tmp_path)

    async def boom(text, slow):
        raise RuntimeError("down")

    monkeypatch.setattr(T, "_edge", boom)
    tok = signup(client)
    assert client.get("/api/tts", params={"text": "はい"}, headers=H(tok)).status_code == 503
