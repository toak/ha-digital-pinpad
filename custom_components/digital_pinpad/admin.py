"""Authenticated admin operations, independent of the guest HTTPS server."""
from __future__ import annotations

import base64
import copy
from . import assurance
import time

from .const import MAX_VALIDITY_DAYS
from .access import validate_schedule, within_schedule
from .openers import InvalidOpenerError, GuestNotFoundError, resolve_guest_openers, assigned_openers, validate_assignment
from .security import DuplicatePinError, InvalidPinError, decrypt_display_pin, eligible, valid_new_pin


class AdminError(Exception):
    """Safe, credential-free error for the administrator panel."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _duplicate_error(exc: DuplicatePinError) -> AdminError:
    # Let the authenticated panel resolve the name from its existing guest list.
    suffix = f" [{exc.guest_id}]" if exc.guest_id else ""
    return AdminError("duplicate_pin", "This PIN already belongs to a saved guest." + suffix)


async def admin_operation(runtime, message: dict, *, is_admin: bool, fresh=False):
    """Never return credential material except an explicitly requested PIN."""
    if not is_admin:
        raise AdminError("unauthorized", "Administrator access is required.")
    if runtime is None or runtime.closed or runtime.data is None:
        raise AdminError("not_running", "Digital PIN Pad is not running. Check the integration settings.")
    action = message.get("action")
    if action in ("start_review", "finish_review", "set_policy"):
        try:
            await assurance.change(runtime, message, fresh)
        except PermissionError as exc:
            raise AdminError("fresh_login", "Sign in again in a new HA browser session within five minutes.") from exc
        except ValueError as exc:
            raise AdminError("review_changed", "Refresh and check your selections before confirming.") from exc
        return {}
    if action == "audit":
        async with runtime.lock:
            return {"events": list(reversed(assurance.history(runtime.data)))}
    if action == "get":
        async with runtime.lock:
            now = time.time()
            data = runtime.data
            return {
                "security": assurance.report(runtime),
                "enabled": data["enabled"],
                "url": runtime.network.origin,
                "wifi": getattr(getattr(runtime, "entry", None), "data", {}).get("wifi_ssid", ""),
                "tls_expiry": runtime.tls.expires.timestamp() if hasattr(runtime,"tls") else None,
                "tls_error": getattr(getattr(runtime,"tls",None),"error",False),
                "qr": base64.b64encode(runtime.qr_png).decode("ascii"),
                "max_days": MAX_VALIDITY_DAYS,
                "openers": runtime.opener_choices(),
                "default_opener": runtime.openers[0],
                "timezone": runtime.timezone,
                "status_entities": runtime.status_entity_choices(),
                "guests": [
                    {"id": g["id"], "name": g["name"], "expires": g["expires"],
                     "starts": g.get("starts"), "use_count": g.get("use_count",0), "last_used": g.get("last_used"),
                     "notify_usage": g.get("notify_usage",True), "greet": g.get("greet",False),
                     "remaining": g["remaining"], "paused": g.get("paused", False), "schedule": g.get("schedule"),
                     "active": eligible(g, now) and not g.get("paused", False),
                     "allowed_now": eligible(g, now) and within_schedule(g, now, runtime.timezone), "recoverable": bool(assurance.policy(data)["recoverable"] and g.get("display_pin") and data.get("display_key")),
                     "openers": list(assigned_openers(g)), "opener_configured": bool(resolve_guest_openers(g, runtime.openers))}
                    for g in data["guests"]
                ],
                "activity": [
                    {**({"guest_id": item["guest_id"]} if item.get("guest_id") else {}), "time": item["time"], "action": item["action"], "name": item["name"], "opener": item.get("opener"), "openers": item.get("openers", [])}
                    for item in reversed(data["log"][-200:])
                ],
            }
    if action in ("reveal", "share", "share_visible"):
        async with runtime.lock:
            settings = assurance.policy(runtime.data)
            if action != "share_visible" and settings["recent_login"] and not fresh:
                raise AdminError("fresh_login", "Sign in again in a new HA browser session within five minutes.")
            guest = next((g for g in runtime.data["guests"]
                          if g["id"] == message.get("guest_id")), None)
            if guest is None:
                raise AdminError("not_found", "This PIN is no longer active.")
            if action == "share" and (
                guest.get("paused") or guest["remaining"] == 0
                or (guest["expires"] is not None and guest["expires"] <= time.time())
                or not resolve_guest_openers(guest, runtime.openers)
            ):
                raise AdminError("not_found", "This guest cannot be shared.")
            if action != "share_visible" and not settings["recoverable"]:
                raise AdminError("not_recoverable", "This PIN cannot be displayed.")
            data = copy.deepcopy(runtime.data)
            assurance.record(data, action, guest["id"])
            await runtime.write(data)
            if action == "share_visible":
                return {}
            pin = decrypt_display_pin(guest, runtime.data.get("display_key"))
            if pin is None:
                raise AdminError("not_recoverable", "This PIN cannot be displayed. Create a replacement if needed.")
            if action == "share":
                return {
                    "id": guest["id"], "name": guest["name"], "pin": pin,
                    "openers": list(resolve_guest_openers(guest, runtime.openers)),
                    "starts": guest.get("starts"), "expires": guest["expires"],
                    "remaining": guest["remaining"], "schedule": guest.get("schedule"),
                }
            return {"pin": pin}
    if action == "create":
        name = message.get("name")
        days, uses = message.get("days"), message.get("uses")
        pin = message.get("pin", "")
        if not isinstance(name, str) or not name.strip() or len(name.strip()) > 60:
            raise AdminError("invalid_guest", "Enter a guest name of up to 60 characters.")
        if (type(days) is not int or not 0 <= days <= MAX_VALIDITY_DAYS or
                type(uses) is not int or not 0 <= uses <= 500):
            raise AdminError("invalid_guest", "Check the validity and maximum openings.")
        if not isinstance(pin, str) or (pin and not valid_new_pin(pin)):
            raise AdminError("invalid_pin", "Enter exactly six digits or leave the PIN blank.")
        try:
            targets = validate_assignment(message.get("openers", [message["opener"]] if "opener" in message else [runtime.openers[0]]), runtime.openers)
            schedule = validate_schedule(message.get("schedule"))
            options = {k:message[k] for k in ("starts","notify_usage","greet") if k in message}
            return await runtime.create_guest(name, days, uses, pin, list(targets), schedule, **options)
        except InvalidOpenerError as exc:
            raise AdminError("invalid_opener", "Select one or more configured openers.") from exc
        except InvalidPinError as exc:
            raise AdminError("invalid_pin", "Enter exactly six digits or leave the PIN blank.") from exc
        except DuplicatePinError as exc:
            raise _duplicate_error(exc) from exc
        except ValueError as exc:
            raise AdminError("invalid_guest", "Check guest details and the maximum of 50 saved PINs.") from exc
    if action in ("edit", "set_paused"):
        if message.get("confirm") is not True:
            raise AdminError("confirmation_required", "Confirm changing this PIN.")
        guest_id = message.get("guest_id")
        if not isinstance(guest_id, str) or not guest_id:
            raise AdminError("invalid_guest", "Select a guest.")
        try:
            if action == "set_paused":
                await runtime.set_guest_paused(guest_id, message.get("paused"))
            else:
                changes = {key: message[key] for key in ("name", "pin", "days", "uses", "schedule", "openers", "starts", "notify_usage", "greet") if key in message}
                if "pin" in changes and (not isinstance(changes["pin"], str) or (changes["pin"] and not valid_new_pin(changes["pin"]))):
                    raise InvalidPinError("Invalid PIN")
                if changes.get("pin") and message.get("replace_pin") is not True:
                    raise AdminError("confirmation_required", "Confirm replacing the existing PIN.")
                if message.get("replace_pin") is True and not changes.get("pin"):
                    raise InvalidPinError("Missing replacement PIN")
                await runtime.edit_guest(guest_id, changes)
        except GuestNotFoundError as exc:
            raise AdminError("not_found", "This PIN does not exist.") from exc
        except InvalidOpenerError as exc:
            raise AdminError("invalid_opener", "Select one or more configured openers.") from exc
        except InvalidPinError as exc:
            raise AdminError("invalid_pin", "Enter exactly six digits or leave the PIN blank.") from exc
        except DuplicatePinError as exc:
            raise _duplicate_error(exc) from exc
        except ValueError as exc:
            raise AdminError("invalid_guest", "Check guest details, validity and schedule.") from exc
        return {}
    if action == "set_state_source":
        try:
            await runtime.set_state_source(message.get("opener"), message.get("state_source"))
        except (ValueError, InvalidOpenerError) as exc:
            raise AdminError("invalid_setting", "Select an existing status entity.") from exc
        return {}
    if action == "clear_limits":
        if message.get("confirm") is not True:
            raise AdminError("confirmation_required", "Confirm clearing persistent attempt limits.")
        await runtime.clear_failed_checks()
        return {}
    if action == "set_openers":
        if message.get("confirm") is not True:
            raise AdminError("confirmation_required", "Confirm changing this PIN's openers.")
        guest_id = message.get("guest_id")
        if not isinstance(guest_id, str) or not guest_id:
            raise AdminError("invalid_guest", "Select a saved guest.")
        try:
            targets = validate_assignment(message.get("openers"), runtime.openers)
            await runtime.set_guest_openers(guest_id, list(targets))
        except InvalidOpenerError as exc:
            raise AdminError("invalid_opener", "Select one or more configured openers.") from exc
        except GuestNotFoundError as exc:
            raise AdminError("not_found", "This PIN is no longer active.") from exc
        return {}
    if action == "set_opener_name":
        try:
            await runtime.set_opener_name(message.get("opener"), message.get("name"))
        except InvalidOpenerError as exc:
            raise AdminError("invalid_opener", "Select a configured opener.") from exc
        except ValueError as exc:
            raise AdminError("invalid_name", "Enter a display name of up to 80 characters.") from exc
        return {}
    if action == "revoke":
        guest_id = message.get("guest_id")
        if not isinstance(guest_id, str) or not guest_id:
            raise AdminError("invalid_guest", "Select a saved guest.")
        await runtime.revoke(guest_id)
        return {}
    if action == "revoke_all":
        if message.get("confirm") is not True:
            raise AdminError("confirmation_required", "Confirm revoking all PINs.")
        await runtime.revoke_all()
        return {}
    if action == "set_enabled":
        if type(message.get("enabled")) is not bool:
            raise AdminError("invalid_setting", "Choose whether PIN access is enabled.")
        if message["enabled"] and runtime.data.get("review_hold"):
            raise AdminError("review_required", "Complete the security review before enabling access.")
        await runtime.set_enabled(message["enabled"])
        return {}
    raise AdminError("invalid_action", "Unknown operation.")
