"""Authenticated admin operations, independent of the guest HTTPS server."""
from __future__ import annotations

import base64
import time

from .const import MAX_VALIDITY_DAYS
from .security import DuplicatePinError, InvalidPinError, decrypt_display_pin, eligible, valid_new_pin


class AdminError(Exception):
    """Safe, credential-free error for the administrator panel."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


async def admin_operation(runtime, message: dict, *, is_admin: bool):
    """Never return credential material except an explicitly requested PIN."""
    if not is_admin:
        raise AdminError("unauthorized", "Administrator access is required.")
    if runtime is None or runtime.closed or runtime.data is None:
        raise AdminError("not_running", "Digital PIN Pad is not running. Check the integration settings.")
    action = message.get("action")
    if action == "get":
        async with runtime.lock:
            now = time.time()
            data = runtime.data
            return {
                "enabled": data["enabled"],
                "url": runtime.network.origin,
                "qr": base64.b64encode(runtime.qr_png).decode("ascii"),
                "max_days": MAX_VALIDITY_DAYS,
                "guests": [
                    {"id": g["id"], "name": g["name"], "expires": g["expires"],
                     "remaining": g["remaining"], "recoverable": bool(g.get("display_pin") and data.get("display_key"))}
                    for g in data["guests"] if eligible(g, now)
                ],
                "activity": [
                    {"time": item["time"], "action": item["action"], "name": item["name"]}
                    for item in reversed(data["log"][-50:])
                ],
            }
    if action == "reveal":
        async with runtime.lock:
            guest = next((g for g in runtime.data["guests"]
                          if g["id"] == message.get("guest_id") and eligible(g, time.time())), None)
            if guest is None:
                raise AdminError("not_found", "This PIN is no longer active.")
            pin = decrypt_display_pin(guest, runtime.data.get("display_key"))
            if pin is None:
                raise AdminError("not_recoverable", "This PIN cannot be displayed. Create a replacement if needed.")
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
            return {"pin": await runtime.create_guest(name, days, uses, pin)}
        except InvalidPinError as exc:
            raise AdminError("invalid_pin", "Enter exactly six digits or leave the PIN blank.") from exc
        except DuplicatePinError as exc:
            raise AdminError("duplicate_pin", "This PIN already belongs to an active guest.") from exc
        except ValueError as exc:
            raise AdminError("invalid_guest", "Check guest details and the maximum of 50 active PINs.") from exc
    if action == "revoke":
        guest_id = message.get("guest_id")
        if not isinstance(guest_id, str) or not guest_id:
            raise AdminError("invalid_guest", "Select an active guest.")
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
        await runtime.set_enabled(message["enabled"])
        return {}
    raise AdminError("invalid_action", "Unknown operation.")
