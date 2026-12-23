"""HA lifecycle and guest administration."""
from __future__ import annotations

import asyncio
import copy
import logging
import secrets
import ssl
import time
from pathlib import Path
from aiohttp import web
from cryptography.fernet import Fernet
from homeassistant.helpers.storage import Store
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.exceptions import ConfigEntryNotReady

from .const import DOMAIN, MAX_GUESTS, MAX_LOG, OPEN_DOMAINS, BELL_DOMAINS
from .security import (allocate_pin, consume_use, digest_pin, eligible, grant_limits,
                       match_pin, parse_network, encrypt_display_pin)
from .openers import (bind_legacy_guests, configured_openers, resolve_guest_opener,
                      InvalidOpenerError, GuestNotFoundError)
from .qr import render_qr_png
from .webserver import create_app

_LOGGER = logging.getLogger(__name__)

def prepare_files(cert: str, key: str):
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(cert, key)
    base = Path(__file__).parent / "web"
    assets = {name: (base / name).read_text(encoding="utf-8")
              for name in ("index.html", "style.css", "app.js")}
    return context, assets

class DigitalPinpad:
    def __init__(self, hass, entry):
        self.hass = hass
        self.entry = entry
        self.store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}", private=True, atomic_writes=True)
        self.lock = asyncio.Lock()
        self.data = None
        self.runner = None
        self.closed = False
        self.stop_listener = None

    async def start(self):
        stage = "validating network settings"
        try:
            cfg = self.entry.data
            self.openers = configured_openers(cfg)
            self.network = parse_network(cfg.get("bind"), cfg["port"], cfg.get("subnet"), cfg["url"],
                                         cfg.get("additional_hosts"))
            stage = "loading guest storage"
            self.data = await self.store.async_load()
            if self.data is None:
                self.data = {"salt": secrets.token_hex(32), "enabled": True, "guests": [], "log": []}
                await self.store.async_save(self.data)
            # Corrupt/unexpected stored data must not start a door service.
            if (not isinstance(self.data["enabled"], bool) or
                len(bytes.fromhex(self.data["salt"])) != 32 or
                not isinstance(self.data["guests"], list) or not isinstance(self.data["log"], list)):
                raise ValueError("Invalid storage")
            # Also handle legacy storage restored after a config entry migration.
            if bind_legacy_guests(self.data, self.openers[0]):
                await self.store.async_save(self.data)
            stage = "loading TLS certificate and web files"
            context, assets = await self.hass.async_add_executor_job(
                prepare_files, cfg["certificate"], cfg["private_key"])
            stage = "generating guest QR code"
            qr_png = await self.hass.async_add_executor_job(render_qr_png, self.network.origin)
            self.qr_png = qr_png
            stage = f"starting HTTPS listener on {self.network.bind}:{self.network.port}"
            self.runner = web.AppRunner(create_app(self.network, assets, self.unlock, self.ring, qr_png=qr_png,
                                                                        wifi_ssid=cfg.get("wifi_ssid") or ""),
                                        access_log=None, shutdown_timeout=2)
            await self.runner.setup()
            site = web.TCPSite(self.runner, self.network.bind, self.network.port, ssl_context=context)
            await site.start()
        except Exception as exc:
            await self.close()
            # Only include OS error details for TLS/listener failures. Do not
            # print guest storage contents or credentials in setup messages.
            detail = type(exc).__name__
            if isinstance(exc, OSError) and stage != "loading guest storage":
                detail += f": {exc}"
            raise ConfigEntryNotReady(f"Digital PIN Pad could not start while {stage}: {detail}") from exc
        self.stop_listener = self.hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, self.on_stop)

    async def on_stop(self, _event):
        await self.close()

    async def close(self):
        self.closed = True
        if self.stop_listener:
            self.stop_listener()
            self.stop_listener = None
        if self.runner:
            runner, self.runner = self.runner, None
            await runner.cleanup()
        # Do not let an old instance write over storage after a reconfigure.
        async with self.lock:
            pass

    async def write(self, data):
        await self.store.async_save(data)
        self.data = data

    def append_log(self, data, action, label, opener=None):
        item = {"time": time.time(), "action": action, "name": label}
        if opener is not None:
            item["opener"] = opener
        data["log"] = (data["log"] + [item])[-MAX_LOG:]

    def opener_choices(self):
        choices = []
        for entity in self.openers:
            state = self.hass.states.get(entity)
            name = state.attributes.get("friendly_name") if state is not None else None
            choices.append({"id": entity, "name": str(name or entity)})
        return choices

    def opener_name(self, entity):
        return next((item["name"] for item in self.opener_choices() if item["id"] == entity), str(entity or "—"))

    async def set_enabled(self, enabled):
        async with self.lock:
            if self.closed:
                raise ValueError("Service is not running")
            data = copy.deepcopy(self.data)
            data["enabled"] = bool(enabled)
            self.append_log(data, "enabled" if enabled else "disabled", "Admin")
            await self.write(data)

    async def create_guest(self, name, days, uses, requested_pin=None, opener=None):
        if not name.strip():
            raise ValueError("Invalid guest settings")
        async with self.lock:
            if self.closed:
                raise ValueError("Service is not running")
            opener = self.openers[0] if opener is None else opener
            if opener not in self.openers:
                raise InvalidOpenerError("Opener is not configured")
            expires, remaining = grant_limits(days, uses, time.time())
            data = copy.deepcopy(self.data)
            # Expired / exhausted grants are discarded automatically.
            data["guests"] = [g for g in data["guests"] if eligible(g, time.time())]
            if len(data["guests"]) >= MAX_GUESTS:
                raise ValueError("Too many active guests")
            pin, digest = await self.hass.async_add_executor_job(
                allocate_pin, requested_pin, data["salt"], data["guests"])
            # Keep the existing scrypt hash as the authoritative login credential.
            # The separate encrypted copy is only used by administrator UI.
            if "display_key" not in data:
                data["display_key"] = Fernet.generate_key().decode("ascii")
            guest = {"id": secrets.token_hex(12), "name": name.strip()[:60],
                     "digest": digest, "expires": expires, "remaining": remaining, "opener": opener,
                     "display_pin": encrypt_display_pin(pin, data["display_key"])}
            data["guests"].append(guest)
            self.append_log(data, "created", guest["name"], opener)
            await self.write(data)
            return pin

    async def set_guest_opener(self, guest_id, opener):
        async with self.lock:
            if self.closed or opener not in self.openers:
                raise InvalidOpenerError("Opener is not configured")
            data = copy.deepcopy(self.data)
            guest = next((g for g in data["guests"]
                          if g["id"] == guest_id and eligible(g, time.time())), None)
            if guest is None:
                raise GuestNotFoundError("Guest is no longer active")
            if guest.get("opener") == opener:
                return
            guest["opener"] = opener
            self.append_log(data, "opener_changed", guest["name"], opener)
            await self.write(data)

    async def revoke(self, guest_id):
        async with self.lock:
            if self.closed:
                raise ValueError("Service is not running")
            data = copy.deepcopy(self.data)
            guest = next((g for g in data["guests"] if g["id"] == guest_id), None)
            if guest:
                data["guests"].remove(guest)
                self.append_log(data, "revoked", guest["name"], guest.get("opener"))
                await self.write(data)

    async def revoke_all(self):
        async with self.lock:
            if self.closed:
                raise ValueError("Service is not running")
            data = copy.deepcopy(self.data)
            data["guests"] = []
            self.append_log(data, "revoked_all", "Admin")
            await self.write(data)

    async def dispatch(self, entity, domains):
        domain = entity.split(".", 1)[0]
        service = domains.get(domain)
        if self.closed or not service or not self.hass.services.has_service(domain, service):
            return False
        state = self.hass.states.get(entity)
        if state is None or state.state in ("unavailable", "unknown"):
            return False
        # The request cannot choose the service, entity or payload.
        await self.hass.services.async_call(domain, service, {"entity_id": entity}, blocking=True)
        return True

    async def unlock(self, pin):
        async with self.lock:
            if self.closed or not self.data["enabled"]:
                return False
            digest = await self.hass.async_add_executor_job(digest_pin, pin, self.data["salt"])
            guest = match_pin(digest, self.data["guests"])
            if not eligible(guest, time.time()):
                return False
            data = copy.deepcopy(self.data)
            admitted = next(g for g in data["guests"] if g["id"] == guest["id"])
            if self.closed or not eligible(admitted, time.time()):
                return False
            opener = resolve_guest_opener(admitted, self.openers)
            if opener is None:
                return False
            # Reserve the use before issuing a physical command. No refund on
            # ambiguous failure: it could have opened despite a service error.
            consume_use(admitted)
            self.append_log(data, "opening_requested", admitted["name"], opener)
            await self.write(data)
            ok = False
            try:
                ok = await self.dispatch(opener, OPEN_DOMAINS)
            except Exception:
                _LOGGER.warning("Digital PIN Pad door action did not return success")
            final = copy.deepcopy(self.data)
            self.append_log(final, "opening_dispatched" if ok else "opening_failed", admitted["name"], opener)
            try:
                await self.write(final)
            except Exception:
                _LOGGER.error("Digital PIN Pad could not persist door outcome")
            self.hass.bus.async_fire(f"{DOMAIN}_opening", {"guest": admitted["name"], "dispatched": ok, "opener": opener})
            return ok

    async def ring(self):
        if self.closed:
            return False
        try:
            ok = await self.dispatch(self.entry.data["bell"], BELL_DOMAINS)
        except Exception:
            ok = False
        self.hass.bus.async_fire(f"{DOMAIN}_bell", {"dispatched": ok})
        return ok
