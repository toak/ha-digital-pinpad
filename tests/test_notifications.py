"""Recipient validation and independent notification delivery."""
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from custom_components.digital_pinpad.notifications import configured_notification_targets, send_pin_usage


class NotificationTests(unittest.IsolatedAsyncioTestCase):
    def test_optional_targets_and_deduplication(self):
        self.assertEqual(configured_notification_targets({}), ())
        self.assertEqual(configured_notification_targets({"notification_targets":[]}), ())
        self.assertEqual(configured_notification_targets({"notification_targets":["notify.a","notify.b","notify.a"]}), ("notify.a","notify.b"))
        for bad in ("notify.a", None, ["script.bad"], ["notify.*"], ["notify.a,notify.b"], ["Notify.a"], [None]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                configured_notification_targets({"notification_targets":bad})

    async def test_independent_recipient_delivery(self):
        async def send(domain, action, data, *, target, blocking):
            if target["entity_id"] == "notify.bad":
                raise RuntimeError("Unavailable")
        hass=SimpleNamespace(services=SimpleNamespace(has_service=Mock(return_value=True),async_call=AsyncMock(side_effect=send)))
        with self.assertLogs("custom_components.digital_pinpad.notifications",level="WARNING"):
            await send_pin_usage(hass, ("notify.bad","notify.good"), "Family", "Garage")
        self.assertEqual(hass.services.async_call.await_count, 2)
        for call in hass.services.async_call.await_args_list:
            self.assertEqual(call.args,("notify","send_message",{"title":"Digital PIN Pad","message":"Family used a PIN to request opening: Garage."}))

    async def test_no_recipients_or_no_service(self):
        hass=SimpleNamespace(services=SimpleNamespace(has_service=Mock(return_value=False),async_call=AsyncMock()))
        await send_pin_usage(hass, (), "Family", "Garage")
        hass.services.has_service.assert_not_called()
        with self.assertLogs("custom_components.digital_pinpad.notifications",level="WARNING"):
            await send_pin_usage(hass, ("notify.phone",), "Family", "Garage")
        hass.services.async_call.assert_not_awaited()
