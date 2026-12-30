"""Aggregate sensors containing no credentials or names."""
from datetime import datetime, timezone, timedelta
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass, SensorStateClass
from homeassistant.helpers.event import async_track_time_interval
from .assurance import report
from .features import active_count
from .const import DOMAIN


async def async_setup_entry(hass, entry, async_add_entities):
    rt = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([PinpadSensor(rt, key, title) for key, title in (
        ("security_status","Security status"), ("active_pins","Active PINs"), ("last_used","Last PIN use"),
        ("failed_count","Rejected PINs"), ("certificate_expiry","Certificate expiry"))])


class PinpadSensor(SensorEntity):
    _attr_should_poll = False

    def __init__(self, rt, key, title):
        self.rt = rt
        self.key = key
        self._attr_name = f"Digital PIN Pad {title}"
        self._attr_unique_id = f"{rt.entry.entry_id}_{key}"
        if key in ("last_used","certificate_expiry"):
            self._attr_device_class = SensorDeviceClass.TIMESTAMP
        if key == "failed_count":
            self._attr_state_class = SensorStateClass.TOTAL_INCREASING

    async def async_added_to_hass(self):
        self.rt.listeners.add(self.async_write_ha_state)
        self.async_on_remove(lambda: self.rt.listeners.discard(self.async_write_ha_state))
        if self.key == "active_pins":
            async def tick(_now):
                self.async_write_ha_state()
            self.async_on_remove(async_track_time_interval(self.hass, tick, timedelta(minutes=1)))

    @property
    def native_value(self):
        if self.key == "active_pins":
            return active_count(self.rt)
        if self.key == "security_status":
            status = report(self.rt)
            if status["hold"]:
                return "review_required"
            if "Access review due" in status["warnings"]:
                return "review_due"
            return "attention" if status["warnings"] or any(g["flags"] for g in status["grants"]) else "clear"
        if self.key == "last_used":
            stamp = self.rt.data.get("last_used")
            return datetime.fromtimestamp(stamp, timezone.utc) if stamp else None
        if self.key == "certificate_expiry":
            return self.rt.tls.expires
        return self.rt.data.get(self.key, 0)
