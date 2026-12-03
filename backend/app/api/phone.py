"""/phone: a page for the computer that shows a QR code so a phone on the same Wi-Fi can open (and install) NIHON."""
from __future__ import annotations

import io
import ipaddress
import socket
from pathlib import Path
from typing import List

import qrcode
import qrcode.image.svg
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, Response

router = APIRouter(tags=["phone"])
APK = Path(__file__).resolve().parents[3] / "apk" / "nihon.apk"  # built by tools/build_apk.ps1


def baked_server() -> str:
    """The server address built into apk/nihon.apk (written by tools/build_apk.ps1), or '' if unknown."""
    try:
        return APK.with_name("server.txt").read_text(encoding="ascii").strip()
    except OSError:
        return ""


def lan_ips() -> List[str]:
    """This computer's private addresses (what a phone on the same Wi-Fi can reach)."""
    found: List[str] = []
    try:  # the UDP "connect" trick finds the outgoing interface without sending a packet
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        found.append(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip not in found and not ip.startswith("127.") and not ip.startswith("169.254."):
                found.append(ip)
    except OSError:
        pass
    return [ip for ip in found if ipaddress.ip_address(ip).is_private]


def _local_only(request: Request) -> None:
    """The page reveals the computer's network address, so only this computer or its LAN may open it."""
    host = request.client.host if request.client else ""
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        raise HTTPException(403, "local_only")
    if not (ip.is_loopback or ip.is_private):
        raise HTTPException(403, "local_only")


def _svg(url: str) -> str:
    img = qrcode.make(url, image_factory=qrcode.image.svg.SvgPathImage, box_size=10, border=2)
    buf = io.BytesIO()
    img.save(buf)
    return buf.getvalue().decode()


@router.get("/phone/qr.svg", include_in_schema=False)
def qr(request: Request, url: str):
    _local_only(request)
    if not url.startswith(("http://", "https://")) or len(url) > 200:
        raise HTTPException(400, "bad_url")
    return Response(_svg(url), media_type="image/svg+xml", headers={"Cache-Control": "no-store"})


@router.get("/download/nihon.apk", include_in_schema=False)
def download_apk(request: Request):
    """The Android app. Only this computer and its Wi-Fi may download it."""
    _local_only(request)
    if not APK.is_file():
        raise HTTPException(404, "apk_not_built")
    return FileResponse(APK, media_type="application/vnd.android.package-archive", filename="NIHON.apk",
                        headers={"Cache-Control": "no-store"})


@router.get("/phone", include_in_schema=False, response_class=HTMLResponse)
def phone(request: Request):
    _local_only(request)
    port = request.url.port or 80
    urls = [f"http://{ip}:{port}" for ip in lan_ips()] or [f"http://YOUR-PC-IP:{port}"]
    main = urls[0]
    if APK.is_file():
        apk_url = f"{main}/download/nihon.apk"
        apk_block = (
            f'<div class="qr">{_svg(apk_url)}<div>'
            f'<p><b>1.</b> Put the phone on the <b>same Wi-Fi</b> as this computer.<br>'
            f'<b>2.</b> Scan this code with the phone camera and tap the link (or type <code>{apk_url}</code>). The file <code>NIHON.apk</code> ({APK.stat().st_size // 1024} KB) downloads.<br>'
            f'<b>3.</b> Open it. Android asks to <b>allow installs from this source</b> (Chrome or Files): allow it, then tap <b>Install</b>. '
            f'A Play Protect notice is normal for an app that is not from the Play Store.<br>'
            f'<b>4.</b> Open NIHON. On the first screen check the <b>server address</b> says <code>{main}</code>, then sign up or log in.</p>'
            f'<p>Or by USB cable (phone in developer mode): <code>adb install apk/nihon.apk</code></p></div></div>'
        )
        baked = baked_server()
        if baked and baked != main:
            apk_block += (
                f'<p style="background:#fff8e6;border:2px solid #f6e2a8;border-radius:12px;padding:10px"><b>Heads up:</b> this app file was built for '
                f'<code>{baked}</code>, but this laptop is now <code>{main}</code> (the Wi-Fi address changed). The app still installs: on its first screen tap '
                f'<b>Change</b> under "Laptop server", type <code>{main}</code> and tap <b>Save and test</b>. '
                f'To bake in the new address instead, run <code>tools/run_phone.ps1</code> again (it rebuilds the app when the address changed).</p>'
            )
    else:
        apk_block = '<p>The app file has not been built yet. On this computer run <code>powershell -ExecutionPolicy Bypass -File tools/build_apk.ps1</code> and reload this page.</p>'
    others = "".join(f"<li><code>{u}</code></li>" for u in urls[1:])
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>NIHON on your phone</title>
<style>
body{{font-family:system-ui,Segoe UI,sans-serif;background:#faf7f2;color:#1f1f2e;margin:0;padding:24px}}
.wrap{{max-width:760px;margin:0 auto;display:grid;gap:18px}}
h1{{margin:0;color:#bc002d}} .card{{background:#fff;border:2px solid #e5e0d8;border-radius:18px;padding:18px}}
.qr{{display:flex;gap:24px;align-items:center;flex-wrap:wrap}} .qr svg{{width:240px;height:240px;border:2px solid #e5e0d8;border-radius:12px;background:#fff}}
code{{background:#f1ece4;padding:2px 8px;border-radius:8px;font-size:1.05em}} ol li{{margin:8px 0}} .warn{{background:#fff8e6;border-color:#f6e2a8}}
</style></head><body><div class="wrap">
<h1>日本 NIHON on your phone</h1>
<div class="card"><b>Android app (recommended)</b>
{apk_block}</div>
<div class="card qr">{_svg(main)}<div>
<p><b>Or open it in the phone's browser</b> (same Wi-Fi):<br>scan this code or type</p>
<p><code>{main}</code></p>{('<p>Other addresses to try:</p><ul>' + others + '</ul>') if others else ''}</div></div>
<div class="card warn"><b>Browser-only option: install the web version (Android Chrome)</b>
<p>Phones only allow installing apps, offline mode and the microphone on secure (https) pages. A home Wi-Fi address is plain http, so tell Chrome to trust it for testing:</p>
<ol>
<li>On the phone open Chrome and go to <code>chrome://flags/#unsafely-treat-insecure-origin-as-secure</code></li>
<li>Type <code>{main}</code> in the box, set it to <b>Enabled</b>, tap <b>Relaunch</b>.</li>
<li>Open <code>{main}</code> again, log in, then use the menu (&#8942;) &rarr; <b>Install app</b> (or the <b>Install NIHON</b> button in the app).</li>
<li>Open the app once while online and wait for “Lesson saved on this phone”. After that it works with no internet.</li>
</ol>
<p>On an iPhone, Safari has no such flag, so use an https link instead (a hosted copy or a secure tunnel), then Share &rarr; Add to Home Screen.</p></div>
<div class="card"><b>If the phone cannot connect</b><ul>
<li>Windows Firewall may ask to allow Python/uvicorn on <i>private networks</i>. Click <b>Allow</b>.</li>
<li>Some guest or office Wi-Fi networks block devices from talking to each other.</li>
<li>The computer must stay on and the server must be running.</li></ul></div>
</div></body></html>"""
