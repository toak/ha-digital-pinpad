"""Single-use, account-bound Companion actions. No guest-side approval route."""
import asyncio
import copy
import logging
import secrets
import time
from datetime import datetime
from zoneinfo import ZoneInfo
from .const import OPEN_DOMAINS, BELL_DOMAINS

_LOGGER = logging.getLogger(__name__)


def phones(hass):
    from homeassistant.util import slugify
    result = {}
    seen = set()
    for entry in hass.config_entries.async_entries("mobile_app"):
        name = entry.data.get("device_name", "")
        service = slugify(f"mobile_app_{name}")
        uid = entry.data.get("user_id")
        if service in seen:
            result = {k:v for k,v in result.items() if v[0] != service}
            continue
        seen.add(service)
        if name and uid and hass.services.has_service("notify", service):
            result[entry.entry_id] = (service, uid, name)
    return result


def quiet_now(cfg, zone):
    if not cfg.get("quiet_enabled"):
        return False
    clock = datetime.now(ZoneInfo(zone)).strftime("%H:%M")
    start, end = cfg["quiet_start"], cfg["quiet_end"]
    return start <= clock < end if start < end else clock >= start or clock < end


class Doorbell:
    def __init__(self, rt):
        self.rt = rt
        self.generation = 0
        self.pending = {}
        self.cfg = rt.entry.data
        self.unsubscribe = rt.hass.bus.async_listen("mobile_app_notification_action", self.respond)

    def clear(self):
        self.generation += 1
        self.pending.clear()

    def close(self):
        self.clear()
        self.unsubscribe()

    async def push(self, phone, service, uid, opener, generation):
        rt = self.rt
        de = rt.notification_language == "de"
        data = {"title":"Türklingel" if de else "Doorbell",
                "message":"Jemand hat über das digitale Pinpad geklingelt." if de else "Someone rang the doorbell via the Digital PIN Pad."}
        if rt.closed or self.generation != generation:
            return False
        token = None
        if opener and rt.data["enabled"] and self.cfg.get("bell_users", {}).get(phone) == uid:
            token = "PINPAD_" + secrets.token_urlsafe(32)
            self.pending[token] = (time.monotonic()+60, phone, uid, opener)
            name = rt.opener_name(opener)
            data["data"] = {"actions":[{"action":token, "authenticationRequired":True,
                                         "title":f"{name} öffnen" if de else f"Open {name}"}]}
        try:
            async with asyncio.timeout(8):
                await rt.hass.services.async_call("notify", service, data, blocking=True)
            return True
        except Exception:
            self.pending.pop(token, None)
            _LOGGER.warning("Digital PIN Pad could not send a bell notification")
            return False

    async def ring(self):
        rt, cfg = self.rt, self.cfg
        self.clear()
        jobs = []
        quiet = quiet_now(cfg, rt.timezone)
        entity = cfg.get("quiet_bell") if quiet else cfg["bell"]
        if entity and entity not in rt.openers:
            jobs.append(rt.dispatch(entity, BELL_DOMAINS))
        if cfg.get("bell_phones"):
            devices = phones(rt.hass)
            opener = cfg.get("bell_opener")
            for phone in dict.fromkeys(cfg["bell_phones"]):
                if phone in devices:
                    service, uid, _ = devices[phone]
                    jobs.append(self.push(phone, service, uid, opener if opener in rt.openers else None, self.generation))
        results = await asyncio.gather(*jobs, return_exceptions=True)
        return any(result is True for result in results)

    async def respond(self, event):
        token = event.data.get("action")
        if not isinstance(token, str) or token not in self.pending:
            return
        rt = self.rt
        until, phone, uid, opener = self.pending[token]
        if not uid or getattr(event.context,"user_id",None) != uid:
            return
        user = await rt.hass.auth.async_get_user(uid)
        async with rt.lock:
            if (not user or not user.is_active or rt.closed or not rt.data["enabled"]
                    or token not in self.pending or time.monotonic() >= until
                    or self.cfg.get("bell_users", {}).get(phone) != uid
                    or phone not in self.cfg.get("bell_phones", ())
                    or phones(rt.hass).get(phone, (None, None))[1] != uid
                    or opener != self.cfg.get("bell_opener") or opener not in rt.openers):
                return
            self.clear()
            data = copy.deepcopy(rt.data)
            rt.append_log(data, "bell_approved", user.name or "Companion", opener)
            generation = self.generation
            await rt.write(data)
            if rt.closed or self.generation != generation or time.monotonic() >= until:
                return
            try:
                ok = await rt.dispatch(opener, OPEN_DOMAINS)
            except Exception:
                ok = False
            data = copy.deepcopy(rt.data)
            rt.append_log(data, "bell_dispatched" if ok else "opening_failed", user.name or "Companion", opener)
            await rt.write(data)
