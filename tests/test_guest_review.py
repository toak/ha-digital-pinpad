"""Exercise the actual options flow with simulated HA form helpers."""
import importlib
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch


class Flow:
    def __init_subclass__(cls, **kwargs):
        pass

    def async_show_form(self, **kwargs):
        return kwargs


class GuestReviewTests(unittest.IsolatedAsyncioTestCase):
    async def test_confirmation_required_before_write(self):
        modules = {key: MagicMock() for key in (
            "probatio", "homeassistant", "homeassistant.components",
            "homeassistant.exceptions", "homeassistant.helpers", "homeassistant.util",
        )}
        modules["homeassistant"].config_entries = SimpleNamespace(
            ConfigFlow=Flow, OptionsFlow=Flow)
        with patch.dict(sys.modules, modules):
            config = importlib.import_module("custom_components.digital_pinpad.config_flow")
            flow = config.GuestOptionsFlow()
            runtime = SimpleNamespace(
                openers=("lock.front", "cover.garage"),
                opener_choices=lambda: [
                    {"id": "lock.front", "name": "Haustüre"},
                    {"id": "cover.garage", "name": "Garage"},
                ],
                create_guest=AsyncMock(return_value={"pin":"001234","guest_id":"new"}),
            )
            flow.hass = SimpleNamespace(data={config.DOMAIN: {"entry": runtime}})
            flow.config_entry = SimpleNamespace(entry_id="entry")
            review = await flow.async_step_add_guest({
                "guest_display_name": " Judy ", "openers": ["cover.garage"],
                "days": 0, "uses": 0,
            })
            self.assertEqual(review["step_id"], "confirm_guest")
            self.assertEqual(review["description_placeholders"],
                             {"guest": "Judy", "openers": "Garage", "days": "0", "uses": "0", "count": "1", "total": "2"})
            denied = await flow.async_step_confirm_guest({
                "guest_access_code": "001234", "confirm": False,
            })
            self.assertIn("confirm", denied["errors"])
            self.assertNotIn("001234", repr(flow._pending_guest))
            runtime.create_guest.assert_not_awaited()
            result = await flow.async_step_confirm_guest({
                "guest_access_code": "001234", "confirm": True,
            })
            runtime.create_guest.assert_awaited_once_with(
                "Judy", 0, 0, "001234", ["cover.garage"])
            self.assertEqual(result["step_id"], "show_pin")
            self.assertIsNone(flow._pending_guest)
