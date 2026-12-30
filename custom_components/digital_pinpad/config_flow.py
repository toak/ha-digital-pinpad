"""Administrator configuration and PIN management in HA's UI."""
from __future__ import annotations

from datetime import datetime, timezone
import time
try:
    import probatio as vol
except ImportError:
    import voluptuous as vol
from homeassistant import config_entries
from homeassistant.components import network
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import selector
from homeassistant.util import dt as dt_util

from .const import DOMAIN, DEFAULT_PORT, OPEN_DOMAINS, BELL_DOMAINS, MAX_VALIDITY_DAYS, PANEL_PATH
from .security import detect_local_network, DuplicatePinError, parse_network, eligible, InvalidPinError, valid_wifi_ssid
from .certificates import load_pair
from .branding import prepare_brand
from .doorbell import phones
import re
from .notifications import configured_notification_targets, configured_invalid_pin_alerts, configured_notification_language
from .openers import configured_openers, InvalidOpenerError, GuestNotFoundError

def entity_field(domains, *, multiple=False):
    return selector.EntitySelector(selector.EntitySelectorConfig(domain=list(domains), multiple=multiple))

def setup_schema(hass):
    choices = [{"value":key,"label":info[2]} for key,info in phones(hass).items()]
    return vol.Schema({
        vol.Required("door"): entity_field(OPEN_DOMAINS),
        vol.Optional("additional_openers", default=[]): entity_field(OPEN_DOMAINS, multiple=True),
        vol.Required("bell"): entity_field(BELL_DOMAINS),
        vol.Optional("notification_targets", default=[]): entity_field(("notify",), multiple=True),
        vol.Optional("notify_invalid_pin", default=False): bool,
        vol.Optional("notification_language", default="en"): selector.SelectSelector(selector.SelectSelectorConfig(options=[{"value":"en","label":"English"},{"value":"de","label":"Deutsch"}], mode=selector.SelectSelectorMode.DROPDOWN)),
        vol.Optional("bell_phones",default=[]): selector.SelectSelector(selector.SelectSelectorConfig(options=choices,multiple=True,mode=selector.SelectSelectorMode.DROPDOWN)),
        vol.Optional("bell_opener"): entity_field(OPEN_DOMAINS),
        vol.Optional("automation_switch",default=False): bool,
        vol.Optional("quiet_enabled",default=False): bool,
        vol.Optional("quiet_start",default="21:00"): str,
        vol.Optional("quiet_end",default="07:00"): str,
        vol.Optional("quiet_bell"): entity_field(BELL_DOMAINS),
        vol.Optional("guest_title",default=""): str,
        vol.Optional("guest_color",default="#21744f"): str,
        vol.Optional("custom_logo",default=False): bool,
        vol.Optional("bind", default="0.0.0.0"): str,
        vol.Optional("subnet", default=""): str,
        vol.Required("port", default=DEFAULT_PORT): vol.All(vol.Coerce(int), vol.Range(min=1024, max=65535)),
        vol.Required("url"): str,
        vol.Optional("wifi_ssid", default=""): str,
        vol.Optional("additional_hosts", default=""): str,
        vol.Required("certificate", default="/ssl/fullchain.pem"): str,
        vol.Required("private_key", default="/ssl/privkey.pem"): str,
    })

def local_time(timestamp):
    if timestamp is None:
        return "∞"
    return dt_util.as_local(datetime.fromtimestamp(timestamp, timezone.utc)).strftime("%d.%m.%Y %H:%M")

class DigitalPinpadConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 2

    async def _detect_network(self):
        try:
            return detect_local_network(await network.async_get_adapters(self.hass))
        except (HomeAssistantError, OSError):
            return None

    async def _validate_settings(self, user_input):
        try:
            settings = parse_network(user_input.get("bind"), user_input["port"], user_input.get("subnet"),
                                     user_input["url"], user_input.get("additional_hosts"))
            openers = configured_openers(user_input)
        except (TypeError, ValueError):
            return {"base": "invalid_settings"}
        try:
            recipients = configured_notification_targets(user_input)
        except ValueError:
            return {"notification_targets": "invalid_notification_targets"}
        try:
            invalid_pin_alerts = configured_invalid_pin_alerts(user_input)
        except ValueError:
            return {"notify_invalid_pin": "invalid_notification_setting"}
        try:
            language = configured_notification_language(user_input)
        except ValueError:
            return {"notification_language": "invalid_notification_language"}
        devices = phones(self.hass)
        for field in ("quiet_bell","bell_opener"):
            user_input[field] = user_input.get(field) or ""
        if (user_input["quiet_bell"] in openers or
                (user_input["bell_opener"] and (user_input["bell_opener"] not in openers or not user_input["bell_phones"])) or
                any(k not in devices for k in user_input["bell_phones"]) or
                (user_input["quiet_enabled"] and not (user_input["quiet_bell"] or user_input["bell_phones"])) or
                user_input["quiet_start"] == user_input["quiet_end"] or
                any(not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", user_input[k]) for k in ("quiet_start","quiet_end"))):
            return {"base":"invalid_bell"}
        try:
            await self.hass.async_add_executor_job(prepare_brand,user_input,self.hass.config.config_dir)
        except (OSError,ValueError,ImportError):
            return {"base":"invalid_brand"}
        user_input["bell_users"] = {k:devices[k][1] for k in user_input["bell_phones"]}
        wifi_ssid = user_input.get("wifi_ssid") or ""
        if not valid_wifi_ssid(wifi_ssid):
            return {"wifi_ssid": "invalid_wifi_ssid"}
        try:
            await self.hass.async_add_executor_job(load_pair, user_input["certificate"], user_input["private_key"], settings.host.split(":")[0])
        except (OSError, ValueError, TypeError):
            return {"base": "invalid_certificate"}
        # Explicitly persist defaults, including a cleared subnet override,
        # so reconfiguration cannot accidentally retain the previous CIDR.
        user_input["bind"] = settings.bind
        user_input["subnet"] = str(settings.network) if settings.network is not None else ""
        user_input["additional_hosts"] = user_input.get("additional_hosts") or ""
        user_input["wifi_ssid"] = wifi_ssid
        user_input["additional_openers"] = list(openers[1:])
        user_input["notification_targets"] = list(recipients)
        user_input["notify_invalid_pin"] = invalid_pin_alerts
        user_input["notification_language"] = language
        return {}

    async def async_step_user(self, user_input=None):
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")
        errors = {}
        if user_input is not None:
            errors = await self._validate_settings(user_input)
            if not errors:
                return self.async_create_entry(title="Digital PIN Pad", data=user_input)
        detected = await self._detect_network() or ("—", "—")
        if user_input is None:
            schema = setup_schema(self.hass)
        else:
            schema = self.add_suggested_values_to_schema(setup_schema(self.hass), user_input)
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors,
            description_placeholders={"detected_bind": detected[0], "detected_subnet": detected[1]})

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
            setup_schema(self.hass), {k:v for k,v in (entry.data if user_input is None else user_input).items() if v != "" or k not in ("bell_opener","quiet_bell")}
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
            "manage", "add_guest", "view_guests", "change_opener", "opener_name", "revoke_guest", "revoke_all", "enable", "activity", "url"
        ])

    async def async_step_manage(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title="", data={})
        return self.async_show_form(step_id="manage", data_schema=vol.Schema({}),
            description_placeholders={"panel_path": "/" + PANEL_PATH})

    async def async_step_add_guest(self, user_input=None):
        runtime = self.runtime
        if runtime is None:
            return self.async_abort(reason="not_running")
        errors = {}
        self._pending_guest = None
        if user_input is not None:
            name = user_input["guest_display_name"].strip()
            selected = user_input["openers"]
            if not name or len(name) > 60:
                errors["guest_display_name"] = "invalid_guest"
            elif not selected or not set(selected).issubset(runtime.openers):
                errors["openers"] = "invalid_opener"
            else:
                # The review step collects the PIN. Never put it in the draft.
                self._pending_guest = (name, user_input["days"], user_input["uses"], list(selected))
                return await self.async_step_confirm_guest()
        schema = vol.Schema({
            vol.Required("guest_display_name"): str,
            vol.Required("openers", default=[runtime.openers[0]]): self._opener_selector(),
            vol.Required("days", default=1): vol.All(vol.Coerce(int), vol.Range(min=0, max=MAX_VALIDITY_DAYS)),
            vol.Required("uses", default=0): vol.All(vol.Coerce(int), vol.Range(min=0, max=500)),
        })
        if user_input is not None:
            schema = self.add_suggested_values_to_schema(schema, user_input)
        return self.async_show_form(step_id="add_guest", errors=errors, data_schema=schema)

    async def async_step_confirm_guest(self, user_input=None):
        runtime = self.runtime
        if runtime is None:
            return self.async_abort(reason="not_running")
        if not getattr(self, "_pending_guest", None):
            return await self.async_step_add_guest()
        name, days, uses, selected = self._pending_guest
        choices = {item["id"]: item["name"] for item in runtime.opener_choices()}
        if not set(selected).issubset(choices):
            return await self.async_step_add_guest()
        errors = {}
        if user_input is not None:
            if user_input.get("confirm") is not True:
                errors["confirm"] = "confirm_opener"
            else:
                try:
                    created = await runtime.create_guest(
                        name, days, uses, user_input.get("guest_access_code"), selected)
                except InvalidOpenerError:
                    return await self.async_step_add_guest()
                except InvalidPinError:
                    errors["guest_access_code"] = "invalid_pin"
                except DuplicatePinError:
                    errors["guest_access_code"] = "duplicate_pin"
                except ValueError:
                    errors["base"] = "invalid_guest"
                else:
                    self.pin = created["pin"]
                    self._pending_guest = None
                    return await self.async_step_show_pin()

        def label(value):
            # Keep administrator-provided names inside Markdown code spans.
            return " ".join(value.replace("`", "ʼ").split())

        return self.async_show_form(
            step_id="confirm_guest", errors=errors,
            description_placeholders={
                "guest": label(name),
                "days": str(days), "uses": str(uses),
                "count": str(len(selected)), "total": str(len(choices)),
                "openers": ", ".join(label(choices[key]) for key in selected),
            },
            data_schema=vol.Schema({
                vol.Optional("guest_access_code", default=""): selector.TextSelector(
                    selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)),
                vol.Required("confirm", default=False): bool,
            }),
        )

    def _opener_selector(self, multiple=True):
        options = [{"value": item["id"], "label": item["name"]} for item in self.runtime.opener_choices()]
        return selector.SelectSelector(selector.SelectSelectorConfig(options=options, mode=selector.SelectSelectorMode.DROPDOWN, multiple=multiple))

    async def async_step_change_opener(self, user_input=None):
        runtime = self.runtime
        if runtime is None:
            return self.async_abort(reason="not_running")
        guests = [g for g in runtime.data["guests"] if eligible(g, time.time())]
        if not guests:
            return self.async_abort(reason="no_guests")
        errors = {}
        if user_input is not None:
            if not user_input["confirm"]:
                errors["confirm"] = "confirm_opener"
            else:
                try:
                    await runtime.set_guest_openers(user_input["guest"], user_input["openers"])
                except GuestNotFoundError:
                    return self.async_abort(reason="no_guests")
                except InvalidOpenerError:
                    errors["openers"] = "invalid_opener"
                else:
                    return self.async_create_entry(title="", data={})
        options = [{"value": g["id"], "label": f'{g["name"]} · {runtime.opener_names(g)}'} for g in guests]
        schema = vol.Schema({
            vol.Required("guest"): selector.SelectSelector(selector.SelectSelectorConfig(options=options, mode=selector.SelectSelectorMode.DROPDOWN)),
            vol.Required("openers"): self._opener_selector(),
            vol.Required("confirm", default=False): bool,
        })
        return self.async_show_form(step_id="change_opener", data_schema=schema, errors=errors)

    async def async_step_opener_name(self, user_input=None):
        runtime = self.runtime
        if runtime is None:
            return self.async_abort(reason="not_running")
        errors = {}
        if user_input is not None:
            try:
                await runtime.set_opener_name(user_input["opener"], user_input.get("name", ""))
            except InvalidOpenerError:
                errors["opener"] = "invalid_opener"
            except ValueError:
                errors["name"] = "invalid_name"
            else:
                return self.async_create_entry(title="", data={})
        schema = vol.Schema({
            vol.Required("opener"): self._opener_selector(multiple=False),
            vol.Optional("name", default=""): str,
        })
        return self.async_show_form(step_id="opener_name", data_schema=schema, errors=errors)

    async def async_step_show_pin(self, user_input=None):
        if user_input is not None:
            self.pin = None
            return self.async_create_entry(title="", data={})
        return self.async_show_form(step_id="show_pin", data_schema=vol.Schema({}),
            description_placeholders={"pin": self.pin})

    async def async_step_view_guests(self, user_input=None):
        runtime = self.runtime
        if runtime is None:
            return self.async_abort(reason="not_running")
        guests = [g for g in runtime.data["guests"] if eligible(g, time.time())]
        if not guests:
            return self.async_abort(reason="no_guests")
        if user_input is not None:
            guest = next((g for g in guests if g["id"] == user_input["guest"]), None)
            if guest is None:
                return self.async_abort(reason="no_guests")
            from .admin import admin_operation, AdminError
            try:
                result = await admin_operation(runtime, {"action": "reveal", "guest_id": guest["id"]}, is_admin=True)
                pin = result["pin"]
            except AdminError as exc:
                return self.async_abort(reason="fresh_login" if exc.code == "fresh_login" else "pin_not_recoverable")
            if pin is None:
                return self.async_abort(reason="pin_not_recoverable")
            return await self.async_step_view_saved_pin(pin=pin)
        options = [
            {"value": g["id"], "label": f'{g["name"]} · {runtime.opener_names(g)} · {local_time(g["expires"])} · {g["remaining"] if g["remaining"] is not None else "∞"}×'}
            for g in guests
        ]
        return self.async_show_form(step_id="view_guests", data_schema=vol.Schema({
            vol.Required("guest"): selector.SelectSelector(selector.SelectSelectorConfig(options=options, mode=selector.SelectSelectorMode.DROPDOWN))
        }))

    async def async_step_view_saved_pin(self, user_input=None, *, pin=None):
        if user_input is not None or not pin:
            return self.async_create_entry(title="", data={})
        return self.async_show_form(step_id="view_saved_pin", data_schema=vol.Schema({}),
            description_placeholders={"pin": pin})

    async def async_step_revoke_guest(self, user_input=None):
        runtime = self.runtime
        if runtime is None:
            return self.async_abort(reason="not_running")
        if user_input is not None:
            await runtime.revoke(user_input["guest"])
            return self.async_create_entry(title="", data={})
        options = [
            {"value": g["id"], "label": f'{g["name"]} · {runtime.opener_names(g)} · {local_time(g["expires"])} · {g["remaining"] if g["remaining"] is not None else "∞"}×'}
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
            if user_input["enabled"] and self.runtime.data.get("review_hold"):
                return self.async_abort(reason="review_required")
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
        lines = [f'{local_time(item["time"])} — {"Invalid PIN" if item["action"] == "invalid_pin" else item["action"]} — {item["name"]}' for item in reversed(self.runtime.data["log"][-15:])]
        log = "\n\n".join(lines) or "—"
        return self.async_show_form(step_id="activity", data_schema=vol.Schema({}),
            description_placeholders={"log": log})

    async def async_step_url(self, user_input=None):
        if self.runtime is None:
            return self.async_abort(reason="not_running")
        if user_input is not None:
            return self.async_create_entry(title="", data={})
        url = self.runtime.network.origin
        return self.async_show_form(step_id="url", data_schema=vol.Schema({}),
            description_placeholders={"url": url, "qr_page": url + "/qr", "qr_image": url + "/qr.png"})
