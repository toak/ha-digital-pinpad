"""Administrator configuration and PIN management in HA's UI."""
from __future__ import annotations

from datetime import datetime, timezone
import time
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.components import network
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import selector
from homeassistant.util import dt as dt_util

from .const import DOMAIN, DEFAULT_PORT, OPEN_DOMAINS, BELL_DOMAINS
from .security import detect_local_network, parse_network, eligible
from .runtime import prepare_files

def entity_field(domains):
    return selector.EntitySelector(selector.EntitySelectorConfig(domain=list(domains)))

def setup_schema(detected=None):
    # Prefilled values are editable. If detection is unavailable, manual input
    # is mandatory rather than binding broadly or guessing a network prefix.
    bind = vol.Required("bind", default=detected[0]) if detected else vol.Required("bind")
    subnet = vol.Required("subnet", default=detected[1]) if detected else vol.Required("subnet")
    return vol.Schema({
        vol.Required("door"): entity_field(OPEN_DOMAINS),
        vol.Required("bell"): entity_field(BELL_DOMAINS),
        bind: str,
        subnet: str,
        vol.Required("port", default=DEFAULT_PORT): vol.All(vol.Coerce(int), vol.Range(min=1024, max=65535)),
        vol.Required("url"): str,
        vol.Required("certificate", default="/ssl/fullchain.pem"): str,
        vol.Required("private_key", default="/ssl/privkey.pem"): str,
    })

def local_time(timestamp):
    return dt_util.as_local(datetime.fromtimestamp(timestamp, timezone.utc)).strftime("%d.%m.%Y %H:%M")

class DigitalPinpadConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def _detect_network(self):
        try:
            return detect_local_network(await network.async_get_adapters(self.hass))
        except (HomeAssistantError, OSError):
            return None

    async def _validate_settings(self, user_input):
        try:
            parse_network(user_input["bind"], user_input["port"], user_input["subnet"], user_input["url"])
            if (user_input["door"] == user_input["bell"] or
                user_input["door"].split(".")[0] not in OPEN_DOMAINS or
                user_input["bell"].split(".")[0] not in BELL_DOMAINS):
                raise ValueError("Invalid target")
        except (TypeError, ValueError):
            return {"base": "invalid_settings"}
        try:
            await self.hass.async_add_executor_job(prepare_files, user_input["certificate"], user_input["private_key"])
        except (OSError, ValueError):
            return {"base": "invalid_certificate"}
        return {}

    async def async_step_user(self, user_input=None):
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")
        errors = {}
        if user_input is not None:
            errors = await self._validate_settings(user_input)
            if not errors:
                return self.async_create_entry(title="Digital PIN Pad", data=user_input)
        if user_input is None:
            schema = setup_schema(await self._detect_network())
        else:
            schema = self.add_suggested_values_to_schema(setup_schema(), user_input)
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_reconfigure(self, user_input=None):
        entry = self._get_reconfigure_entry()
        errors = {}
        if user_input is not None:
            errors = await self._validate_settings(user_input)
            if not errors:
                # The entry ID (and therefore the guest PIN storage) stays the
                # same. Never automatically replace an existing allowed subnet.
                return self.async_update_reload_and_abort(entry, data_updates=user_input)
        detected = await self._detect_network() or ("—", "—")
        schema = self.add_suggested_values_to_schema(
            setup_schema(), dict(entry.data) if user_input is None else user_input
        )
        return self.async_show_form(step_id="reconfigure", errors=errors, data_schema=schema,
            description_placeholders={"detected_bind": detected[0], "detected_subnet": detected[1]})

    @staticmethod
    def async_get_options_flow(config_entry):
        return GuestOptionsFlow()

class GuestOptionsFlow(config_entries.OptionsFlow):
    @property
    def runtime(self):
        return self.hass.data.get(DOMAIN, {}).get(self.config_entry.entry_id)

    async def async_step_init(self, user_input=None):
        if self.runtime is None:
            return self.async_abort(reason="not_running")
        return self.async_show_menu(step_id="init", menu_options=[
            "add_guest", "revoke_guest", "revoke_all", "enable", "activity", "url"
        ])

    async def async_step_add_guest(self, user_input=None):
        if self.runtime is None:
            return self.async_abort(reason="not_running")
        errors = {}
        if user_input is not None:
            try:
                self.pin = await self.runtime.create_guest(
                    user_input["name"], user_input["hours"], user_input["uses"])
            except ValueError:
                errors["base"] = "invalid_guest"
            else:
                return await self.async_step_show_pin()
        return self.async_show_form(step_id="add_guest", errors=errors,
            data_schema=vol.Schema({
                vol.Required("name"): str,
                vol.Required("hours", default=24): vol.All(vol.Coerce(int), vol.Range(min=1, max=720)),
                vol.Required("uses", default=20): vol.All(vol.Coerce(int), vol.Range(min=1, max=500)),
            }))

    async def async_step_show_pin(self, user_input=None):
        if user_input is not None:
            self.pin = None
            return self.async_create_entry(title="", data={})
        return self.async_show_form(step_id="show_pin", data_schema=vol.Schema({}),
            description_placeholders={"pin": self.pin})

    async def async_step_revoke_guest(self, user_input=None):
        runtime = self.runtime
        if runtime is None:
            return self.async_abort(reason="not_running")
        if user_input is not None:
            await runtime.revoke(user_input["guest"])
            return self.async_create_entry(title="", data={})
        options = [
            {"value": g["id"], "label": f'{g["name"]} · {local_time(g["expires"])} · {g["remaining"]}×'}
            for g in runtime.data["guests"] if eligible(g, time.time())
        ]
        if not options:
            return self.async_abort(reason="no_guests")
        return self.async_show_form(step_id="revoke_guest", data_schema=vol.Schema({
            vol.Required("guest"): selector.SelectSelector(selector.SelectSelectorConfig(options=options, mode=selector.SelectSelectorMode.DROPDOWN))
        }))

    async def async_step_revoke_all(self, user_input=None):
        if self.runtime is None:
            return self.async_abort(reason="not_running")
        if user_input is not None:
            if user_input["confirm"]:
                await self.runtime.revoke_all()
            return self.async_create_entry(title="", data={})
        return self.async_show_form(step_id="revoke_all", data_schema=vol.Schema({vol.Required("confirm", default=False): bool}))

    async def async_step_enable(self, user_input=None):
        if self.runtime is None:
            return self.async_abort(reason="not_running")
        if user_input is not None:
            await self.runtime.set_enabled(user_input["enabled"])
            return self.async_create_entry(title="", data={})
        return self.async_show_form(step_id="enable", data_schema=vol.Schema({
            vol.Required("enabled", default=self.runtime.data["enabled"]): bool
        }))

    async def async_step_activity(self, user_input=None):
        if self.runtime is None:
            return self.async_abort(reason="not_running")
        if user_input is not None:
            return self.async_create_entry(title="", data={})
        # The activity details are available to admins only; no PIN is logged.
        lines = [f'{local_time(item["time"])} — {item["action"]} — {item["name"]}' for item in reversed(self.runtime.data["log"][-15:])]
        log = "\n\n".join(lines) or "—"
        return self.async_show_form(step_id="activity", data_schema=vol.Schema({}),
            description_placeholders={"log": log})

    async def async_step_url(self, user_input=None):
        if self.runtime is None:
            return self.async_abort(reason="not_running")
        if user_input is not None:
            return self.async_create_entry(title="", data={})
        return self.async_show_form(step_id="url", data_schema=vol.Schema({}),
            description_placeholders={"url": self.runtime.network.origin + "/"})
