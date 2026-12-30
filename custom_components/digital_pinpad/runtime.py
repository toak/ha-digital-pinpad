"""HA lifecycle and guest administration."""
from __future__ import annotations

import asyncio
import copy
import logging
import secrets
import time
from pathlib import Path
from aiohttp import web
from cryptography.fernet import Fernet
from homeassistant.helpers.storage import Store
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.exceptions import ConfigEntryNotReady

from . import assurance
from .features import preferences, check_range
from .doorbell import Doorbell
from .certificates import Certificates
from .branding import prepare_brand
from .const import DOMAIN, MAX_GUESTS, MAX_LOG, OPEN_DOMAINS, BELL_DOMAINS
from .access import validate_schedule, within_schedule
from .abuse import is_blocked, peer_key, record_failure
from .states import valid_state_source, normalize_state
from .security import (allocate_pin, consume_use, digest_pin, eligible, grant_limits,
                       match_pin, parse_network, encrypt_display_pin)
from .openers import (bind_legacy_guests, configured_openers, resolve_guest_openers,
                      assigned_openers, assign_openers, validate_assignment,
                      InvalidOpenerError, GuestNotFoundError)
from .notifications import (configured_notification_targets, configured_invalid_pin_alerts,
                            send_pin_usage, send_invalid_pin, send_abuse, configured_notification_language)
from .qr import render_qr_png
from .webserver import create_app

_LOGGER = logging.getLogger(__name__)

def read_assets():
    base = Path(__file__).parent / "web"
    assets = {name: (base / name).read_text(encoding="utf-8")
              for name in ("index.html", "style.css", "app.js", "sw.js")}
    return assets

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
        self.sessions = {}
        self.notification_targets = ()
        self.notify_invalid_pin = False
        self.notification_language = "en"
        self.notification_tasks = set()
        self.listeners = set()
        self.bell = None
        self.tls_timer = None

    async def start(self):
        stage = "validating network settings"
        try:
            cfg = self.entry.data
            self.openers = configured_openers(cfg)
            stage = "validating notification settings"
            self.notification_targets = configured_notification_targets(cfg)
            self.notify_invalid_pin = configured_invalid_pin_alerts(cfg)
            self.notification_language = configured_notification_language(cfg)
            stage = "validating network settings"
            self.network = parse_network(cfg.get("bind"), cfg["port"], cfg.get("subnet"), cfg["url"],
                                         cfg.get("additional_hosts"))
            stage = "loading guest storage"
            self.data = await self.store.async_load()
            if self.data is None:
                self.data = assurance.initial_data()
            # Corrupt/unexpected stored data must not start a door service.
            if (not isinstance(self.data["enabled"], bool) or
                len(bytes.fromhex(self.data["salt"])) != 32 or
                not isinstance(self.data["guests"], list) or not isinstance(self.data["log"], list)):
                raise ValueError("Invalid storage")
            # Also handle legacy storage restored after a config entry migration.
            bind_legacy_guests(self.data, self.openers[0])
            assurance.startup(self.data, cfg)
            await self.write(self.data)
            stage = "loading TLS certificate and web files"
            assets = await self.hass.async_add_executor_job(read_assets)
            brand = await self.hass.async_add_executor_job(prepare_brand,cfg,self.hass.config.config_dir)
            self.tls = await self.hass.async_add_executor_job(Certificates, cfg, self.network.host.split(":")[0])
            context = self.tls.initial
            self.bell = Doorbell(self)
            stage = "generating guest QR code"
            qr_png = await self.hass.async_add_executor_job(render_qr_png, self.network.origin)
            self.qr_png = qr_png
            stage = f"starting HTTPS listener on {self.network.bind}:{self.network.port}"
            self.runner = web.AppRunner(create_app(self.network, assets, self.authorize, self.unlock, self.ring, qr_png=qr_png, brand=brand, status=self.session_status,
                                                                        wifi_ssid=cfg.get("wifi_ssid") or ""),
                                        access_log=None, shutdown_timeout=2)
            await self.runner.setup()
            site = web.TCPSite(self.runner, self.network.bind, self.network.port, ssl_context=context)
            await site.start()
            from homeassistant.helpers.event import async_track_time_interval
            from datetime import timedelta
            async def monitor(_now):
                if not self.closed:
                    await self.tls.check(self.hass)
                    await assurance.prune(self)
                    self.refresh()
            self.tls_timer = async_track_time_interval(self.hass, monitor, timedelta(minutes=15))
            await monitor(None)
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
        if self.tls_timer:
            self.tls_timer()
            self.tls_timer = None
        if self.bell:
            self.bell.close()
            self.bell = None
        self.sessions.clear()
        tasks = tuple(self.notification_tasks)
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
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
        # Only invalidate pending review confirmations for changes to access or policy.
        if (data is self.data or any(data.get(k) != self.data.get(k) for k in
                ("guests", "enabled", "policy", "review_hold", "reviewed", "opener_names", "state_sources"))):
            data["security_revision"] = data.get("security_revision", 0) + 1
        await self.store.async_save(data)
        self.data = data
        self.refresh()

    def refresh(self):
        for listener in tuple(getattr(self, "listeners", ())):
            try:
                listener()
            except Exception:
                _LOGGER.warning("Digital PIN Pad entity refresh failed")

    def append_log(self, data, action, label, opener=None, openers=None, guest_id=None):
        assurance.record(data, action, guest_id)
        item = {"time": time.time(), "action": action, "name": label}
        if guest_id:
            item["guest_id"] = guest_id
        if opener is not None:
            item["opener"] = opener
        if openers is not None:
            item["openers"] = list(openers)
        data["log"] = (data["log"] + [item])[-MAX_LOG:]

    def opener_choices(self):
        choices = []
        for entity in self.openers:
            state = self.hass.states.get(entity)
            name = state.attributes.get("friendly_name") if state is not None else None
            alias = self.data.get("opener_names", {}).get(entity)
            source = self.data.get("state_sources", {}).get(entity, "")
            choices.append({"id": entity, "name": str(alias or name or entity), "alias": alias or "",
                            "state_source": source, "state": self.opener_state(entity)})
        return choices

    @property
    def timezone(self):
        return getattr(getattr(self.hass, "config", None), "time_zone", "UTC")

    def opener_state(self, entity):
        source = self.data.get("state_sources", {}).get(entity, "")
        if not source and entity.split(".", 1)[0] in ("cover", "lock"):
            source = entity
        if not source:
            return "not_configured"
        if not valid_state_source(source):
            return "unknown"
        return normalize_state(source, self.hass.states.get(source))

    def status_entity_choices(self):
        return [{"id": state.entity_id, "name": str(state.attributes.get("friendly_name") or state.entity_id)}
                for state in self.hass.states.async_all()
                if valid_state_source(state.entity_id)]

    async def set_state_source(self, opener, source):
        async with self.lock:
            if self.closed or opener not in self.openers:
                raise InvalidOpenerError("Opener is not configured")
            if source != "" and (not valid_state_source(source) or self.hass.states.get(source) is None):
                raise ValueError("Invalid status entity")
            data = copy.deepcopy(self.data)
            sources = data.setdefault("state_sources", {})
            if source:
                sources[opener] = source
            else:
                sources.pop(opener, None)
            assurance.record(data, "source_changed")
            # Changing a status source must not disclose a new entity to old sessions.
            self.sessions.clear()
            await self.write(data)

    def opener_name(self, entity):
        return next((item["name"] for item in self.opener_choices() if item["id"] == entity), str(entity or "—"))

    async def set_opener_name(self, opener, name):
        if (not isinstance(name, str) or len(name.strip()) > 80
                or any(ord(c) < 32 or ord(c) == 127 for c in name)):
            raise ValueError("Invalid display name")
        async with self.lock:
            if self.closed or opener not in self.openers:
                raise InvalidOpenerError("Opener is not configured")
            data = copy.deepcopy(self.data)
            aliases = data.setdefault("opener_names", {})
            if name.strip():
                aliases[opener] = name.strip()
            else:
                aliases.pop(opener, None)
            assurance.record(data, "alias_changed")
            await self.write(data)

    def opener_names(self, guest):
        return ", ".join(self.opener_name(t) for t in assigned_openers(guest)) or "—"

    def invalidate_guest_sessions(self, guest_id):
        self.sessions = {key: session for key, session in self.sessions.items()
                         if session["guest_id"] != guest_id}

    async def set_enabled(self, enabled):
        async with self.lock:
            if self.closed:
                raise ValueError("Service is not running")
            data = copy.deepcopy(self.data)
            self.sessions.clear()
            if getattr(self, "bell", None):
                self.bell.clear()
            if enabled and data.get("review_hold"):
                raise ValueError("Access review required")
            data["enabled"] = bool(enabled)
            self.append_log(data, "enabled" if enabled else "disabled", "Admin")
            await self.write(data)

    @staticmethod
    def store_display(data, guest, pin):
        guest.pop("display_pin", None)
        if assurance.policy(data)["recoverable"]:
            if "display_key" not in data:
                data["display_key"] = Fernet.generate_key().decode("ascii")
            guest["display_pin"] = encrypt_display_pin(pin, data["display_key"])

    async def create_guest(self, name, days, uses, requested_pin=None, openers=None, schedule=None, **options):
        if not name.strip():
            raise ValueError("Invalid guest settings")
        async with self.lock:
            if self.closed:
                raise ValueError("Service is not running")
            targets = validate_assignment([self.openers[0]] if openers is None else openers, self.openers)
            extra = {}
            expires, remaining = grant_limits(days, uses, preferences(extra, options, self.timezone))
            data = copy.deepcopy(self.data)
            # Retain paused/expired/exhausted grants for explicit editing or revocation.
            schedule = validate_schedule(schedule)
            if len(data["guests"]) >= MAX_GUESTS:
                raise ValueError("Too many saved PINs")
            pin, digest = await self.hass.async_add_executor_job(
                allocate_pin, requested_pin, data["salt"], data["guests"])
            # Keep the existing scrypt hash as the authoritative login credential.
            # The separate encrypted copy is only used by administrator UI.
            guest = {"id": secrets.token_hex(12), "name": name.strip()[:60],
                     "digest": digest, "expires": expires, "remaining": remaining, "paused": False, "schedule": schedule,
                     "created": time.time()}
            self.store_display(data, guest, pin)
            assign_openers(guest, targets)
            guest.update(extra)
            data["guests"].append(guest)
            self.append_log(data, "created", guest["name"], openers=targets, guest_id=guest["id"])
            await self.write(data)
            return {"pin": pin, "guest_id": guest["id"]}

    async def set_guest_openers(self, guest_id, openers):
        async with self.lock:
            if self.closed:
                raise InvalidOpenerError("Service is not running")
            targets = validate_assignment(openers, self.openers)
            data = copy.deepcopy(self.data)
            guest = next((g for g in data["guests"]
                          if g["id"] == guest_id), None)
            if guest is None:
                raise GuestNotFoundError("Guest is no longer active")
            if assigned_openers(guest) == targets:
                return
            self.invalidate_guest_sessions(guest_id)
            assign_openers(guest, targets)
            self.append_log(data, "opener_changed", guest["name"], openers=targets, guest_id=guest["id"])
            await self.write(data)

    async def edit_guest(self, guest_id, changes):
        """Apply explicitly supplied fields; blank PIN preserves the credential."""
        async with self.lock:
            if self.closed:
                raise ValueError("Service is not running")
            data = copy.deepcopy(self.data)
            guest = next((g for g in data["guests"] if g["id"] == guest_id), None)
            if guest is None:
                raise GuestNotFoundError("Guest not found")
            if "name" in changes:
                name = changes["name"]
                if not isinstance(name, str) or not name.strip() or len(name.strip()) > 60:
                    raise ValueError("Invalid guest name")
                guest["name"] = name.strip()
            base = preferences(guest, changes, self.timezone)
            if "days" in changes:
                guest["expires"] = grant_limits(changes["days"], 0, base)[0]
            check_range(guest)
            if "uses" in changes:
                guest["remaining"] = grant_limits(0, changes["uses"], time.time())[1]
            if "schedule" in changes:
                guest["schedule"] = validate_schedule(changes["schedule"])
            if "openers" in changes:
                assign_openers(guest, validate_assignment(changes["openers"], self.openers))
            pin = changes.get("pin", "")
            if pin:
                others = [g for g in data["guests"] if g["id"] != guest_id]
                pin, digest = await self.hass.async_add_executor_job(allocate_pin, pin, data["salt"], others)
                guest["digest"] = digest
                self.store_display(data, guest, pin)
            self.invalidate_guest_sessions(guest_id)
            self.append_log(data, "pin_replaced" if pin else "edited", guest["name"], guest_id=guest["id"])
            await self.write(data)

    async def set_guest_paused(self, guest_id, paused):
        if type(paused) is not bool:
            raise ValueError("Invalid pause setting")
        async with self.lock:
            if self.closed:
                raise ValueError("Service is not running")
            data = copy.deepcopy(self.data)
            guest = next((g for g in data["guests"] if g["id"] == guest_id), None)
            if guest is None:
                raise GuestNotFoundError("Guest not found")
            guest["paused"] = paused
            self.invalidate_guest_sessions(guest_id)
            self.append_log(data, "paused" if paused else "resumed", guest["name"], guest_id=guest["id"])
            await self.write(data)

    async def clear_failed_checks(self):
        async with self.lock:
            if self.closed:
                raise ValueError("Service is not running")
            data = copy.deepcopy(self.data)
            data["failed_checks"] = []
            self.append_log(data, "limits_cleared", "Admin")
            await self.write(data)

    async def revoke(self, guest_id):
        async with self.lock:
            if self.closed:
                raise ValueError("Service is not running")
            data = copy.deepcopy(self.data)
            guest = next((g for g in data["guests"] if g["id"] == guest_id), None)
            if guest:
                self.invalidate_guest_sessions(guest_id)
                data["guests"].remove(guest)
                self.append_log(data, "revoked", guest["name"], openers=assigned_openers(guest), guest_id=guest["id"])
                await self.write(data)

    async def revoke_all(self):
        async with self.lock:
            if self.closed:
                raise ValueError("Service is not running")
            data = copy.deepcopy(self.data)
            self.sessions.clear()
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

    async def authorize(self, pin, peer, host):
        """Check PIN without opening anything; create a short-lived in-memory grant."""
        async with self.lock:
            if self.closed or not self.data["enabled"]:
                return None
            source = peer_key(self.data["salt"], peer)
            if is_blocked(self.data, source, time.time()):
                return {"blocked": True}
            digest = await self.hass.async_add_executor_job(digest_pin, pin, self.data["salt"])
            guest = match_pin(digest, self.data["guests"])
            if self.closed:
                return None
            if not eligible(guest, time.time()) or not within_schedule(guest, time.time(), self.timezone):
                self.queue_invalid_pin_notification()
                # Persist only a generic event. Never record the submitted PIN,
                # digest, IP address or identity of an expired grant.
                data = copy.deepcopy(self.data)
                self.append_log(data, "invalid_pin", "Unknown or inactive PIN")
                data["failed_count"] = data.get("failed_count", 0) + 1
                alert = record_failure(data, source, time.time())
                if alert:
                    self.append_log(data, "abuse_detected", "Repeated rejected PINs")
                    if self.notification_targets:
                        self._schedule_notification(send_abuse(self.hass, self.notification_targets, self.notification_language))
                try:
                    await self.write(data)
                except Exception:
                    # Preserve the event in memory if storage is unavailable;
                    # the authentication result must remain a denial.
                    self.data = data
                    _LOGGER.warning("Digital PIN Pad could not persist rejected PIN activity")
                return None
            targets = resolve_guest_openers(guest, self.openers)
            if not targets:
                return None
            now = time.monotonic()
            self.sessions = {k: v for k, v in self.sessions.items() if v.get("status_expires", v["expires"]) > now}
            if len(self.sessions) >= 32:
                return None
            token = secrets.token_urlsafe(32)
            self.sessions[token] = {"guest_id": guest["id"], "peer": peer, "host": host,
                                    "expires": now + 60, "status_expires": now + 60, "targets": set(targets), "visible": set(targets), "used": set()}
            return {"token": token, "expires_in": 60,
                    "greeting": guest["name"] if guest.get("greet") else "",
                    "openers": self._session_openers(self.sessions[token], guest)}

    def _schedule_notification(self, job):
        """Schedule without delaying or changing the access decision."""
        try:
            task = self.hass.async_create_task(job, name="digital_pinpad_pin_notification")
        except Exception:
            job.close()
            _LOGGER.warning("Digital PIN Pad could not schedule a PIN notification")
            return
        self.notification_tasks.add(task)
        task.add_done_callback(self.notification_tasks.discard)

    def queue_pin_notification(self, guest_name, opener):
        """Schedule after committing an admitted use, independently of opening."""
        if self.closed or not self.notification_targets:
            return
        try:
            opener_name = self.opener_name(opener)
            self._schedule_notification(send_pin_usage(
                self.hass, self.notification_targets, guest_name, opener_name, self.notification_language))
        except Exception:
            _LOGGER.warning("Digital PIN Pad could not schedule a PIN usage notification")

    def queue_invalid_pin_notification(self):
        """Alert only on checked-and-rejected PINs, behind the existing rate limiter."""
        if not self.closed and self.notify_invalid_pin and self.notification_targets:
            self._schedule_notification(send_invalid_pin(self.hass, self.notification_targets, self.notification_language))

    def _session_guest(self, session, peer, host, status_only=False):
        if (self.closed or not self.data["enabled"] or session is None
                or (session.get("status_expires", session["expires"]) if status_only else session["expires"]) <= time.monotonic()
                or session["peer"] != peer or session["host"] != host):
            return None
        guest = next((g for g in self.data["guests"] if g["id"] == session["guest_id"]), None)
        if (guest is None or (guest.get("starts") is not None and guest["starts"] > time.time())
                or (guest["expires"] is not None and guest["expires"] <= time.time())
                or not within_schedule(guest, time.time(), self.timezone)):
            return None
        return guest

    def _session_openers(self, session, guest):
        active = eligible(guest, time.time()) and session["expires"] > time.monotonic()
        allowed = set(resolve_guest_openers(guest, self.openers))
        visible = session["visible"] if active else session["used"]
        return [{"id": o["id"], "name": o["name"], "state": o["state"],
                 "can_open": active and o["id"] in session["targets"]}
                for o in self.opener_choices() if o["id"] in visible and o["id"] in allowed]

    async def session_status(self, token, peer, host):
        """Permit limited status viewing only for an authenticated live session."""
        async with self.lock:
            session = self.sessions.get(token)
            guest = self._session_guest(session, peer, host, status_only=True)
            return self._session_openers(session, guest) if guest is not None else None

    async def unlock(self, token, opener, peer, host):
        """Recheck the live grant and consume each selected target at most once."""
        async with self.lock:
            session = self.sessions.get(token)
            guest = self._session_guest(session, peer, host)
            if guest is None or not eligible(guest, time.time()) or opener not in session["targets"]:
                return None
            if opener not in resolve_guest_openers(guest, self.openers):
                return None
            data = copy.deepcopy(self.data)
            admitted = next(g for g in data["guests"] if g["id"] == guest["id"])
            # Reserve this target once, retaining a read-only status view.
            session["targets"].remove(opener)
            session["used"].add(opener)
            # Reserve the use before issuing a physical command. No refund on
            # ambiguous failure: it could have opened despite a service error.
            consume_use(admitted)
            admitted["use_count"] = admitted.get("use_count", 0) + 1
            admitted["last_used"] = data["last_used"] = time.time()
            self.append_log(data, "opening_requested", admitted["name"], opener, guest_id=admitted["id"])
            await self.write(data)
            # A slow storage write may cross the grant boundary.
            if (self._session_guest(session, peer, host) is None or self.closed):
                return None
            if admitted.get("notify_usage", True):
                self.queue_pin_notification(admitted["name"], opener)
            ok = False
            try:
                ok = await self.dispatch(opener, OPEN_DOMAINS)
            except Exception:
                _LOGGER.warning("Digital PIN Pad door action did not return success")
            session["status_expires"] = max(session["status_expires"], time.monotonic() + 60)
            final = copy.deepcopy(self.data)
            self.append_log(final, "opening_dispatched" if ok else "opening_failed", admitted["name"], opener, guest_id=admitted["id"])
            try:
                await self.write(final)
            except Exception:
                _LOGGER.error("Digital PIN Pad could not persist door outcome")
            self.hass.bus.async_fire(f"{DOMAIN}_opening", {"guest": admitted["name"], "dispatched": ok, "opener": opener})
            current_guest = self._session_guest(session, peer, host, status_only=True)
            remaining = self._session_openers(session, current_guest) if current_guest is not None else []
            return {"ok": ok, "openers": remaining, "status_expires_in": max(0, int(session["status_expires"] - time.monotonic()))}

    async def ring(self):
        if self.closed:
            return False
        try:
            ok = await self.bell.ring() if getattr(self, "bell", None) else await self.dispatch(self.entry.data["bell"], BELL_DOMAINS)
        except Exception:
            ok = False
        self.hass.bus.async_fire(f"{DOMAIN}_bell", {"dispatched": ok})
        return ok
