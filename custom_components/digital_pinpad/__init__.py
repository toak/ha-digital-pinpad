"""Digital PIN Pad integration."""
from .const import DOMAIN

async def async_setup_entry(hass, entry):
    from .runtime import DigitalPinpad
    runtime = DigitalPinpad(hass, entry)
    await runtime.start()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = runtime
    return True

async def async_unload_entry(hass, entry):
    runtime = hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    if runtime:
        await runtime.close()
    return True

async def async_remove_entry(hass, entry):
    from homeassistant.helpers.storage import Store
    await Store(hass, 1, f"{DOMAIN}.{entry.entry_id}", private=True, atomic_writes=True).async_remove()
