"""Home Assistant's admin-only custom panel and authenticated WebSocket API."""
from __future__ import annotations

import logging
from pathlib import Path

try:
    import probatio as vol
except ImportError:
    import voluptuous as vol
from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.components.http import StaticPathConfig

from .assurance import recent
from .admin import AdminError, admin_operation
from .const import DOMAIN, PANEL_PATH, PANEL_VERSION

_LOGGER = logging.getLogger(__name__)
_PANEL_ASSET = "/api/digital_pinpad/panel.js"
_PANEL_REGISTERED = f"{DOMAIN}_panel_registered"
_ASSET_REGISTERED = f"{DOMAIN}_panel_asset_registered"
_WS_REGISTERED = f"{DOMAIN}_panel_ws_registered"


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/admin",
    vol.Required("action"): vol.In(("audit", "set_policy", "start_review", "finish_review", "share_visible", "get", "create", "reveal", "share", "revoke", "revoke_all", "set_enabled", "set_openers", "set_opener_name", "edit", "set_paused", "set_state_source", "clear_limits")),
    vol.Optional("revision"): int,
    vol.Optional("erase"): bool,
    vol.Optional("policy"): {vol.Required("recoverable"): bool, vol.Required("recent_login"): bool,
                             vol.Required("startup_hold"): bool, vol.Required("retention"): int,
                             vol.Required("interval"): int},
    vol.Optional("guest_id"): str,
    vol.Optional("opener"): str,
    vol.Optional("openers"): [str],
    vol.Optional("name"): str,
    vol.Optional("pin"): str,
    vol.Optional("days"): int,
    vol.Optional("uses"): int,
    vol.Optional("enabled"): bool,
    vol.Optional("confirm"): bool,
    vol.Optional("replace_pin"): bool,
    vol.Optional("paused"): bool,
    vol.Optional("starts"): str,
    vol.Optional("greet"): bool,
    vol.Optional("notify_usage"): bool,
    vol.Optional("state_source"): str,
    vol.Optional("schedule"): vol.Any(None, {vol.Required("days"): [int], vol.Required("start"): str, vol.Required("end"): str}),
})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_admin(hass, connection, msg):
    """Require admin on every request, not just panel navigation."""
    runtime = next(iter(hass.data.get(DOMAIN, {}).values()), None)
    try:
        result = await admin_operation(runtime, msg, is_admin=connection.user.is_admin, fresh=recent(connection))
    except AdminError as exc:
        connection.send_error(msg["id"], exc.code, str(exc))
    except Exception:
        # Never log the incoming message or raw PIN on a failure.
        _LOGGER.warning("Digital PIN Pad administrator operation failed")
        connection.send_error(msg["id"], "operation_failed", "The operation failed. Refresh and check Home Assistant logs.")
    else:
        connection.send_result(msg["id"], result)


async def async_register_admin_panel(hass):
    """Register once per HA process; only the static JS is served by HTTP."""
    if not hass.data.get(_WS_REGISTERED):
        websocket_api.async_register_command(hass, ws_admin)
        hass.data[_WS_REGISTERED] = True
    if not hass.data.get(_ASSET_REGISTERED):
        await hass.http.async_register_static_paths([
            StaticPathConfig(_PANEL_ASSET, str(Path(__file__).parent / "panel.js"), False)
        ])
        hass.data[_ASSET_REGISTERED] = True
    if not hass.data.get(_PANEL_REGISTERED):
        await panel_custom.async_register_panel(
            hass,
            webcomponent_name="digital-pinpad-panel",
            frontend_url_path=PANEL_PATH,
            sidebar_title="Digital PIN Pad",
            sidebar_icon="mdi:dialpad",
            module_url=f"{_PANEL_ASSET}?v={PANEL_VERSION}",
            require_admin=True,
            config_panel_domain=DOMAIN,
            embed_iframe=False,
            trust_external=True,
        )
        hass.data[_PANEL_REGISTERED] = True


def remove_admin_panel(hass):
    """Remove navigation on unload (the registered API rejects unloaded entries)."""
    if hass.data.pop(_PANEL_REGISTERED, False):
        frontend.async_remove_panel(hass, PANEL_PATH)
