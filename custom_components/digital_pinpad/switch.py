"""PIN access toggle for administrators and trusted HA automations."""
from homeassistant.components.switch import SwitchEntity
from homeassistant.exceptions import Unauthorized
from .const import DOMAIN


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([AccessSwitch(hass.data[DOMAIN][entry.entry_id])])


class AccessSwitch(SwitchEntity):
    _attr_should_poll = False
    _attr_name = "Digital PIN Pad PIN access"
    _attr_icon = "mdi:dialpad"

    def __init__(self, rt):
        self.rt = rt
        self._attr_unique_id = f"{rt.entry.entry_id}_access"

    async def async_added_to_hass(self):
        self.rt.listeners.add(self.async_write_ha_state)
        self.async_on_remove(lambda: self.rt.listeners.discard(self.async_write_ha_state))

    @property
    def is_on(self):
        return self.rt.data["enabled"]

    async def _change(self, enabled):
        uid = getattr(self._context, "user_id", None)
        if not uid and not (self.rt.entry.data.get("automation_switch") is True and getattr(self._context, "parent_id", None)):
            raise Unauthorized()
        if uid:
            user = await self.hass.auth.async_get_user(uid)
            if not user or not user.is_active or not user.is_admin:
                raise Unauthorized()
        await self.rt.set_enabled(enabled)

    async def async_turn_on(self, **kwargs):
        await self._change(True)

    async def async_turn_off(self, **kwargs):
        await self._change(False)
