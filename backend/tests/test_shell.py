"""The served app: security headers, static files, the phone page."""
import ipaddress

import pytest

from app import main
from app.api import phone


def test_api_and_app_get_different_csp(client):
    api = client.get("/api/progress")  # 401, but the header still applies
    assert api.headers["content-security-policy"].startswith("default-src 'none'")
    app = client.get("/healthz")
    csp = app.headers["content-security-policy"]
    assert "script-src 'self'" in csp and "worker-src 'self'" in csp and "frame-ancestors 'none'" in csp
    assert "unsafe-eval" not in csp and "script-src 'unsafe-inline'" not in csp
    assert api.headers["cache-control"] == "no-store"


def test_unknown_api_path_is_404_not_the_app(client):
    assert client.get("/api/does-not-exist").status_code == 404


@pytest.mark.skipif(not main._DIST.exists(), reason="frontend not built")
def test_static_files_and_no_path_traversal(client):
    assert "text/html" in client.get("/").headers["content-type"]
    assert client.get("/manifest.webmanifest").status_code == 200
    sw = client.get("/sw.js")
    assert sw.status_code == 200 and sw.headers["cache-control"] == "no-cache"  # a stale service worker would never update
    for evil in ("/../backend/.env", "/%2e%2e/backend/.env", "/..%5c..%5cbackend%5c.env"):
        r = client.get(evil)
        assert "OPENROUTER" not in r.text and "JWT_SECRET" not in r.text


def test_phone_page_is_local_only(client):
    assert client.get("/phone").status_code == 403  # the test client is not a loopback or LAN address
    assert client.get("/phone/qr.svg", params={"url": "http://192.168.1.2:8000"}).status_code == 403


def test_lan_ips_are_private():
    for ip in phone.lan_ips():
        assert ipaddress.ip_address(ip).is_private


def test_apk_download_is_local_only(client):
    assert client.get("/download/nihon.apk").status_code == 403  # not from the internet, only this PC or its Wi-Fi
