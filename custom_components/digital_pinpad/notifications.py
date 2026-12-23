"""Optional, administrator-configured PIN usage notifications."""
from __future__ import annotations

import asyncio
import logging
import re

_LOGGER = logging.getLogger(__name__)
_NOTIFY_ENTITY = re.compile(r"notify\.[a-z0-9_]+")


def configured_notification_targets(config: dict) -> tuple[str, ...]:
    """Accept only explicit notify entities; an empty selection disables alerts."""
    targets = config.get("notification_targets", [])
    if not isinstance(targets, (list, tuple)) or not all(
        isinstance(entity, str) and _NOTIFY_ENTITY.fullmatch(entity) for entity in targets
    ):
        raise ValueError("Invalid notification recipients")
    return tuple(dict.fromkeys(targets))


def configured_invalid_pin_alerts(config: dict) -> bool:
    """Optional opt-in, disabled for existing installations."""
    enabled = config.get("notify_invalid_pin", False)
    if type(enabled) is not bool:
        raise ValueError("Invalid PIN notification setting")
    return enabled


async def send_pin_usage(hass, recipients: tuple[str, ...], guest_name: str, opener_name: str):
    """Report an admitted opening request, not the physical door state."""
    await _send_notification(hass, recipients, {
        "title": "Digital PIN Pad",
        "message": f"{guest_name} used a PIN to request opening: {opener_name}.",
    })


async def send_invalid_pin(hass, recipients: tuple[str, ...]):
    """Report a rejected credential without retaining PIN or guest data."""
    await _send_notification(hass, recipients, {
        "title": "Digital PIN Pad – Invalid PIN",
        "message": "An invalid or expired PIN was entered on the Digital PIN Pad.",
    })


async def _send_notification(hass, recipients: tuple[str, ...], data: dict):
    """Send independently to each recipient; never include credential material."""
    if not recipients:
        return
    if not hass.services.has_service("notify", "send_message"):
        _LOGGER.warning("Digital PIN Pad PIN notification action is not available")
        return

    async def send(recipient):
        try:
            async with asyncio.timeout(10):
                await hass.services.async_call(
                    "notify", "send_message", dict(data),
                    target={"entity_id": recipient}, blocking=True,
                )
        except Exception:
            # Notification failure must not affect opening or expose guest details.
            _LOGGER.warning("Digital PIN Pad could not send a PIN notification")

    await asyncio.gather(*(send(recipient) for recipient in recipients))
