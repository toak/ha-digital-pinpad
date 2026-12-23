"""Digital PIN Pad integration."""
import logging

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

async def async_setup_entry(hass, entry):
    from .runtime import DigitalPinpad
    runtime = DigitalPinpad(hass, entry)
    await runtime.start()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = runtime
    # The guest server remains operational if the optional frontend cannot register.
    try:
        from .panel import async_register_admin_panel
        await async_register_admin_panel(hass)
    except Exception:
        _LOGGER.warning("Digital PIN Pad management panel could not be registered; use Configure")
    return True

async def async_unload_entry(hass, entry):
    runtime = hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    try:
        from .panel import remove_admin_panel
        remove_admin_panel(hass)
    except Exception:
        _LOGGER.warning("Digital PIN Pad management panel could not be removed")
    if runtime:
        await runtime.close()
    return True

async def async_remove_entry(hass, entry):
    from homeassistant.helpers.storage import Store
    await Store(hass, 1, f"{DOMAIN}.{entry.entry_id}", private=True, atomic_writes=True).async_remove()
