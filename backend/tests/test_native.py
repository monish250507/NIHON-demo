"""The Android app (a WebView on another origin) logs in with a header token instead of cookies."""
from tests.conftest import H

NATIVE = {"X-Client": "native", "X-Requested-With": "nihon"}


def _register(client, email="app@example.com"):
    return client.post("/api/auth/register", json={"email": email, "password": "supersecret123"}, headers={"X-Client": "native"})


def test_refresh_token_only_given_to_native_clients(client):
    web = client.post("/api/auth/register", json={"email": "web@example.com", "password": "supersecret123"})
    assert "refresh_token" not in web.json()  # browsers keep it in the httpOnly cookie, out of reach of scripts
    client.cookies.clear()
    app = _register(client)
    assert len(app.json()["refresh_token"]) > 30


def test_native_refresh_with_header_rotates_and_detects_reuse(client):
    rt = _register(client).json()["refresh_token"]
    client.cookies.clear()  # no cookie at all, like a WebView
    r = client.post("/api/auth/refresh", headers={**NATIVE, "X-Refresh-Token": rt})
    assert r.status_code == 200
    rt2 = r.json()["refresh_token"]
    assert rt2 != rt
    client.cookies.clear()
    replay = client.post("/api/auth/refresh", headers={**NATIVE, "X-Refresh-Token": rt})  # old token used again
    assert replay.status_code == 401 and replay.json()["detail"] == "refresh_reuse_detected"
    client.cookies.clear()
    assert client.post("/api/auth/refresh", headers={**NATIVE, "X-Refresh-Token": rt2}).status_code == 401  # family is dead


def test_header_refresh_still_needs_the_csrf_header(client):
    rt = _register(client, "csrf@example.com").json()["refresh_token"]
    client.cookies.clear()
    assert client.post("/api/auth/refresh", headers={"X-Refresh-Token": rt}).status_code == 403


def test_cors_allows_the_app_origin_and_blocks_others(client):
    ok = client.options("/api/auth/login", headers={"Origin": "http://localhost", "Access-Control-Request-Method": "POST",
                                                    "Access-Control-Request-Headers": "x-client,x-refresh-token,content-type"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost"
    assert "x-refresh-token" in ok.headers.get("access-control-allow-headers", "").lower()
    bad = client.options("/api/auth/login", headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in bad.headers
