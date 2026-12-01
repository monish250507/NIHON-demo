"""/phone: a page for the computer that shows a QR code so a phone on the same Wi-Fi can open (and install) NIHON."""
from __future__ import annotations

import io
import ipaddress
import socket
from typing import List

import qrcode
import qrcode.image.svg
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, Response

router = APIRouter(tags=["phone"])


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


@router.get("/phone", include_in_schema=False, response_class=HTMLResponse)
def phone(request: Request):
    _local_only(request)
    port = request.url.port or 80
    urls = [f"http://{ip}:{port}" for ip in lan_ips()] or [f"http://YOUR-PC-IP:{port}"]
    main = urls[0]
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
<div class="card qr">{_svg(main)}<div>
<p><b>1.</b> Put your phone on the <b>same Wi-Fi</b> as this computer.<br><b>2.</b> Scan the code with the phone camera, or type:</p>
<p><code>{main}</code></p>{('<p>Other addresses to try:</p><ul>' + others + '</ul>') if others else ''}</div></div>
<div class="card warn"><b>To install it and use it offline (one-time setup, Android Chrome)</b>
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
