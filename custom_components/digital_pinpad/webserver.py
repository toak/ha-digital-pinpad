"""An isolated HTTPS frontend. Never registers an unauthenticated HA endpoint."""
from __future__ import annotations

import asyncio
import re
from html import escape
from collections.abc import Awaitable, Callable
from typing import Any
from aiohttp import web

from .security import Limiter, NetworkSettings, valid_pin

HEADERS = {
    "Cache-Control": "no-store",
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Cross-Origin-Resource-Policy": "same-origin",
}

def create_app(settings: NetworkSettings, assets: dict[str, str],
               authorize: Callable,
               unlock: Callable,
               ring: Callable[[], Awaitable[bool]], *,
               qr_png: bytes,
               wifi_ssid: str = "",
               require_tls: bool = True) -> web.Application:
    attempts = Limiter(individual=6, total=18, window=300)
    openings = Limiter(individual=12, total=36, window=60)
    # Bell spam must never consume the PIN limiter.
    rings = Limiter(individual=2, total=4, window=60)
    # Keep one slow PIN verification/dispatch at a time; don't queue requests.
    busy = asyncio.Lock()

    @web.middleware
    async def security(request: web.Request, handler: Any) -> web.StreamResponse:
        peer = request.transport.get_extra_info("peername") if request.transport else None
        if not peer or not settings.allows(peer[0]):
            return web.Response(status=403, text="Nicht erreichbar", headers=HEADERS)
        if require_tls and not request.secure:
            return web.Response(status=403, text="HTTPS nötig", headers=HEADERS)
        host = request.headers.get("Host", "").lower()
        if host not in settings.allowed_hosts:
            return web.Response(status=403, text="Falscher Host", headers=HEADERS)
        # No proxy trust: forwarded headers cannot bypass the actual socket peer.
        if request.method == "POST":
            if request.headers.get("Origin") != f"https://{host}":
                return web.Response(status=403, text="Nicht erlaubt", headers=HEADERS)
        try:
            response = await handler(request)
        except web.HTTPException as exc:
            exc.headers.update(HEADERS)
            raise
        for key, value in HEADERS.items():
            response.headers[key] = value
        return response

    app = web.Application(middlewares=[security], client_max_size=1024)
    def asset(name: str, mime: str):
        async def handler(_: web.Request) -> web.Response:
            return web.Response(text=assets[name], content_type=mime)
        return handler

    def result(ok: bool, message: str, status: int = 200):
        return web.json_response({"ok": ok, "message": message}, status=status)

    async def qr_page(_: web.Request) -> web.Response:
        url = escape(settings.origin, quote=True)
        instruction = (
            f'Mit dem WLAN <strong class="wifi-name">"{escape(wifi_ssid, quote=True)}"</strong> verbinden und QR-Code scannen.'
            if wifi_ssid else "Mit dem WLAN verbinden und QR-Code scannen."
        )
        return web.Response(content_type="text/html", text=f"""<!doctype html>
<html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Digitales Pinpad – QR-Code</title><link rel="stylesheet" href="/style.css"></head>
<body class="qr-page"><main><section class="qr-sign" aria-label="Druckvorlage">
<h1>Digitales Pinpad</h1><p class="qr-instructions">{instruction}</p>
<img src="/qr.png" alt="QR-Code für {url}"><p class="qr-url">{url}</p>
</section>
<nav><a href="/qr.png" download="digital-pinpad-qr.png">QR-Code herunterladen</a>
<a href="/">PIN Pad öffnen</a></nav></main></body></html>""")

    async def qr_image(_: web.Request) -> web.Response:
        return web.Response(body=qr_png, content_type="image/png")

    async def read_json(request):
        if request.content_type != "application/json":
            return None
        try:
            return await asyncio.wait_for(request.json(), timeout=3)
        except (ValueError, asyncio.TimeoutError):
            return None

    async def check_pin(request: web.Request) -> web.Response:
        peer = request.transport.get_extra_info("peername")[0]
        if not attempts.allow(peer):
            return result(False, "Zu viele Versuche. Bitte warte einige Minuten.", 429)
        data = await read_json(request)
        if not isinstance(data, dict) or set(data) != {"pin"} or not valid_pin(data["pin"]):
            return result(False, "Code ungültig oder abgelaufen.", 403)
        if busy.locked():
            return result(False, "Bitte versuche es erneut.", 503)
        try:
            async with busy:
                session = await authorize(data["pin"], peer, request.headers["Host"].lower())
        except Exception:
            return result(False, "Zutritt derzeit nicht möglich. Bitte klingeln.", 503)
        if session is not None:
            return web.json_response({"ok": True, **session})
        return result(False, "Code ungültig oder abgelaufen.", 403)

    async def open_door(request: web.Request) -> web.Response:
        peer = request.transport.get_extra_info("peername")[0]
        if not openings.allow(peer):
            return result(False, "Zu viele Anfragen. Bitte warte einen Moment.", 429)
        data = await read_json(request)
        if (not isinstance(data, dict) or set(data) != {"token", "opener"}
                or not isinstance(data["token"], str) or not re.fullmatch(r"[A-Za-z0-9_-]{43}", data["token"])
                or not isinstance(data["opener"], str)):
            return result(False, "Bitte Zugangscode erneut eingeben.", 403)
        if busy.locked():
            return result(False, "Bitte versuche es erneut.", 503)
        try:
            async with busy:
                outcome = await unlock(data["token"], data["opener"], peer, request.headers["Host"].lower())
        except Exception:
            return result(False, "Zutritt derzeit nicht möglich. Bitte klingeln.", 503)
        if outcome is None:
            return result(False, "Zugriff nicht erlaubt. Bitte Code erneut eingeben.", 403)
        if outcome["ok"]:
            return web.json_response({"ok": True, "message": "Öffner ausgelöst.", "openers": outcome["openers"]})
        return result(False, "Öffner derzeit nicht verfügbar.", 503)

    async def ring_bell(request: web.Request) -> web.Response:
        peer = request.transport.get_extra_info("peername")[0]
        if not rings.allow(peer):
            return result(False, "Bitte warte einen Moment.", 429)
        try:
            ok = await ring()
        except Exception:
            ok = False
        return result(ok, "Klingel ausgelöst." if ok else "Klingel derzeit nicht verfügbar.", 200 if ok else 503)

    app.router.add_get("/", asset("index.html", "text/html"))
    app.router.add_get("/style.css", asset("style.css", "text/css"))
    app.router.add_get("/app.js", asset("app.js", "application/javascript"))
    app.router.add_get("/qr", qr_page)
    app.router.add_get("/qr.png", qr_image)
    app.router.add_post("/api/check", check_pin)
    app.router.add_post("/api/open", open_door)
    app.router.add_post("/api/ring", ring_bell)
    return app
