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
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; manifest-src 'self'; worker-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Opener-Policy": "same-origin",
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
               brand=None,
               status: Callable | None = None,
               require_tls: bool = True) -> web.Application:
    guest_title, color, images = brand or ("", "#21744f", {})
    assets = dict(assets)
    assets["index.html"] = assets["index.html"].replace('data-brand=""', f'data-brand="{escape(guest_title,quote=True)}"')
    if brand:
        rgb = [int(color[i:i+2],16)/255 for i in (1,3,5)]
        luminance = sum(weight * (v/12.92 if v<=0.04045 else ((v+0.055)/1.055)**2.4)
                        for weight,v in zip((.2126,.7152,.0722),rgb))
        ink = "#000" if luminance > .179 else "#fff"
        assets["style.css"] += f"""
:root {{ --accent:{color}; --accent-hover:{color} }}
.primary,.qr-page nav a:first-child {{ color:{ink} }}
.opener-state.moving {{ color:var(--text); border-left:4px solid var(--accent); padding-left:6px }}
h1,#greeting {{ overflow-wrap:anywhere }}
"""
    async def manifest(request):
        return web.json_response({"id":"/","scope":"/","start_url":"/","name":guest_title or "Digital PIN Pad",
            "short_name":(guest_title or "PIN Pad")[:24],"display":"standalone","theme_color":color,
            "icons":[{"src":f"/icon-{size}.png","sizes":f"{size}x{size}","type":"image/png"} for size in images]},
            content_type="application/manifest+json")

    async def icon(request):
        return web.Response(body=images[int(request.match_info["size"])],content_type="image/png")

    attempts = Limiter(individual=6, total=18, window=300)
    openings = Limiter(individual=12, total=36, window=60)
    status_reads = Limiter(individual=45, total=180, window=60)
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

    def result(ok: bool, message: str, status: int = 200, code: str = "error"):
        return web.json_response({"ok": ok, "message": message, "code": code}, status=status)

    async def qr_page(request: web.Request) -> web.Response:
        url = escape(settings.origin, quote=True)
        # Default German for old print links; use explicit choice or browser language.
        lang = request.query.get("lang")
        if lang not in ("de", "en"):
            lang = "de" if request.headers.get("Accept-Language", "de").lower().startswith("de") else "en"
        name = f'<strong class="wifi-name">"{escape(wifi_ssid, quote=True)}"</strong>'
        if lang == "de":
            title, alt, download, open_label = "Digitales Pinpad", "QR-Code für", "QR-Code herunterladen", "PIN Pad öffnen"
            instruction = f'Mit dem WLAN {name} verbinden und QR-Code scannen.' if wifi_ssid else "Mit dem WLAN verbinden und QR-Code scannen."
        else:
            title, alt, download, open_label = "Digital PIN Pad", "QR code for", "Download QR code", "Open PIN pad"
            instruction = f'Connect to Wi-Fi {name} and scan the QR code.' if wifi_ssid else "Connect to Wi-Fi and scan the QR code."
        title = escape(guest_title, quote=True) if guest_title else title
        return web.Response(content_type="text/html", text=f"""<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title><link rel="stylesheet" href="/style.css"></head>
<body class="qr-page"><main><section class="qr-sign" aria-label="{title}">
<h1>{title}</h1><p class="qr-instructions">{instruction}</p>
<img src="/qr.png" alt="{alt} {url}"><p class="qr-url">{url}</p>
</section>
<nav><a href="/qr.png" download="digital-pinpad-qr.png">{download}</a>
<a href="/">{open_label}</a><a href="/qr?lang=de">Deutsch</a><a href="/qr?lang=en">English</a></nav></main></body></html>""")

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
            return result(False, "Zu viele Versuche. Bitte warte einige Minuten.", 429, "rate_limit")
        data = await read_json(request)
        if not isinstance(data, dict) or set(data) != {"pin"} or not valid_pin(data["pin"]):
            return result(False, "Code ungültig oder abgelaufen.", 403, "invalid_pin")
        if busy.locked():
            return result(False, "Bitte versuche es erneut.", 503, "busy")
        try:
            async with busy:
                session = await authorize(data["pin"], peer, request.headers["Host"].lower())
        except Exception:
            return result(False, "Zutritt derzeit nicht möglich. Bitte klingeln.", 503, "unavailable")
        if session is not None and session.get("blocked") is True:
            return result(False, "Zu viele Versuche. Bitte warte einige Minuten.", 429, "rate_limit")
        if session is not None:
            return web.json_response({"ok": True, **session})
        return result(False, "Code ungültig oder abgelaufen.", 403, "invalid_pin")

    async def open_door(request: web.Request) -> web.Response:
        peer = request.transport.get_extra_info("peername")[0]
        if not openings.allow(peer):
            return result(False, "Zu viele Anfragen. Bitte warte einen Moment.", 429, "rate_limit")
        data = await read_json(request)
        if (not isinstance(data, dict) or set(data) != {"token", "opener"}
                or not isinstance(data["token"], str) or not re.fullmatch(r"[A-Za-z0-9_-]{43}", data["token"])
                or not isinstance(data["opener"], str)):
            return result(False, "Bitte Zugangscode erneut eingeben.", 403, "session_expired")
        if busy.locked():
            return result(False, "Bitte versuche es erneut.", 503, "busy")
        try:
            async with busy:
                outcome = await unlock(data["token"], data["opener"], peer, request.headers["Host"].lower())
        except Exception:
            return result(False, "Zutritt derzeit nicht möglich. Bitte klingeln.", 503, "unavailable")
        if outcome is None:
            return result(False, "Zugriff nicht erlaubt. Bitte Code erneut eingeben.", 403, "session_expired")
        if outcome["ok"]:
            return web.json_response({"ok": True, "message": "Öffner ausgelöst.", "code": "dispatched", "openers": outcome["openers"], "status_expires_in": outcome.get("status_expires_in", 60)})
        return result(False, "Öffner derzeit nicht verfügbar.", 503, "opener_failed")

    async def read_status(request: web.Request) -> web.Response:
        peer = request.transport.get_extra_info("peername")[0]
        if not status_reads.allow(peer):
            return result(False, "Bitte warte einen Moment.", 429, "rate_limit")
        data = await read_json(request)
        if (status is None or not isinstance(data, dict) or set(data) != {"token"}
                or not isinstance(data["token"], str) or not re.fullmatch(r"[A-Za-z0-9_-]{43}", data["token"])):
            return result(False, "Bitte Zugangscode erneut eingeben.", 403, "session_expired")
        if busy.locked():
            return result(False, "Bitte versuche es erneut.", 503, "busy")
        try:
            async with busy:
                choices = await status(data["token"], peer, request.headers["Host"].lower())
        except Exception:
            return result(False, "Zutritt derzeit nicht möglich.", 503, "unavailable")
        if choices is None:
            return result(False, "Bitte Zugangscode erneut eingeben.", 403, "session_expired")
        return web.json_response({"ok": True, "openers": choices})

    async def ring_bell(request: web.Request) -> web.Response:
        peer = request.transport.get_extra_info("peername")[0]
        if not rings.allow(peer):
            return result(False, "Bitte warte einen Moment.", 429, "rate_limit")
        if await read_json(request) != {}:
            return result(False, "Nicht erlaubt", 403, "bell_failed")
        try:
            ok = await ring()
        except Exception:
            ok = False
        return result(ok, "Klingel ausgelöst." if ok else "Klingel derzeit nicht verfügbar.", 200 if ok else 503, "bell_ok" if ok else "bell_failed")

    app.router.add_get("/", asset("index.html", "text/html"))
    app.router.add_get("/style.css", asset("style.css", "text/css"))
    app.router.add_get("/app.js", asset("app.js", "application/javascript"))
    if brand:
        app.router.add_get("/manifest.webmanifest",manifest)
        app.router.add_get("/icon-{size:192|512}.png",icon)
        app.router.add_get("/sw.js",asset("sw.js","application/javascript"))
    app.router.add_get("/qr", qr_page)
    app.router.add_get("/qr.png", qr_image)
    app.router.add_post("/api/check", check_pin)
    app.router.add_post("/api/open", open_door)
    app.router.add_post("/api/status", read_status)
    app.router.add_post("/api/ring", ring_bell)
    return app
