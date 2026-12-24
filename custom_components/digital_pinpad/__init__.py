"""Digital PIN Pad integration."""
import logging

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

async def async_migrate_entry(hass, entry):
    """Bind pre-multi-opener PINs to the old door before reconfiguration."""
    if entry.version == 1:
        from homeassistant.helpers.storage import Store
        from .openers import bind_legacy_guests, configured_openers

        try:
            original = configured_openers(entry.data)[0]
            store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}", private=True, atomic_writes=True)
            data = await store.async_load()
            if data is not None and bind_legacy_guests(data, original):
                await store.async_save(data)
        except Exception:
            _LOGGER.error("Digital PIN Pad could not migrate existing opener assignments")
            return False
        hass.config_entries.async_update_entry(entry, version=2)
    return entry.version == 2

async def async_setup_entry(hass, entry):
    from .runtime import DigitalPinpad
    runtime = DigitalPinpad(hass, entry)
    await runtime.start()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = runtime
    try:
        await hass.config_entries.async_forward_entry_setups(entry, ["sensor", "switch"])
    except Exception:
        hass.data[DOMAIN].pop(entry.entry_id, None)
        await runtime.close()
        raise
    # The guest server remains operational if the optional frontend cannot register.
    try:
        from .panel import async_register_admin_panel
        await async_register_admin_panel(hass)
    except Exception:
        _LOGGER.warning("Digital PIN Pad management panel could not be registered; use Configure")
    return True

async def async_unload_entry(hass, entry):
    if not await hass.config_entries.async_unload_platforms(entry, ["sensor", "switch"]):
        return False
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
