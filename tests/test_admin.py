"""Verify the admin API's authorization, credential boundaries and commands."""
import asyncio
import time
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from cryptography.fernet import Fernet

from custom_components.digital_pinpad.admin import AdminError, admin_operation
from custom_components.digital_pinpad.security import encrypt_display_pin


class AdminTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        key = Fernet.generate_key().decode("ascii")
        self.runtime = SimpleNamespace(
            closed=False, lock=asyncio.Lock(), network=SimpleNamespace(origin="https://door.example.test:8787"),
            qr_png=b"fake image",
            data={"enabled": True, "salt": "SECRET", "display_key": key, "guests": [
                {"id": "active", "name": "Family", "expires": None, "remaining": None, "digest": "SECRET",
                 "display_pin": encrypt_display_pin("012345", key)},
                {"id": "legacy", "name": "Legacy", "expires": None, "remaining": 1, "digest": "SECRET"},
                {"id": "expired", "name": "Expired", "expires": time.time()-2, "remaining": 3,
                 "digest": "SECRET", "display_pin": encrypt_display_pin("987654", key)},
            ], "log": [{"time": 42, "action": "created", "name": "Family", "pin": "DO NOT RETURN"}]},
            create_guest=AsyncMock(return_value="012345"), revoke=AsyncMock(),
            revoke_all=AsyncMock(), set_enabled=AsyncMock())

    async def call(self, action, **kwargs):
        return await admin_operation(self.runtime, {"action": action, **kwargs}, is_admin=True)

    async def test_non_admin_cannot_read_or_mutate(self):
        for action in ("get", "create", "reveal", "revoke", "revoke_all", "set_enabled"):
            with self.assertRaises(AdminError) as error:
                await admin_operation(self.runtime, {"action": action}, is_admin=False)
            self.assertEqual(error.exception.code, "unauthorized")
        self.runtime.create_guest.assert_not_awaited()
        self.runtime.revoke.assert_not_awaited()
        self.runtime.revoke_all.assert_not_awaited()
        self.runtime.set_enabled.assert_not_awaited()

    async def test_list_has_no_secrets_and_omits_expired(self):
        result = await self.call("get")
        self.assertEqual([x["id"] for x in result["guests"]], ["active", "legacy"])
        self.assertTrue(result["guests"][0]["recoverable"])
        self.assertFalse(result["guests"][1]["recoverable"])
        for secret in ("display_key", "display_pin", "digest", "salt", "012345", "DO NOT RETURN", "SECRET"):
            self.assertNotIn(secret, str(result))

    async def test_reveal_requires_active_recoverable_pin(self):
        self.assertEqual(await self.call("reveal", guest_id="active"), {"pin": "012345"})
        for id, code in (("legacy", "not_recoverable"), ("expired", "not_found"), ("missing", "not_found")):
            with self.assertRaises(AdminError) as error:
                await self.call("reveal", guest_id=id)
            self.assertEqual(error.exception.code, code)

    async def test_create_and_mutate(self):
        self.assertEqual(await self.call("create", name="New", days=7, uses=0, pin="012345"), {"pin": "012345"})
        self.runtime.create_guest.assert_awaited_once_with("New", 7, 0, "012345")
        for limits in ({"days": 31, "uses": 1}, {"days": True, "uses": 1}, {"days": 1, "uses": -1}):
            with self.assertRaises(AdminError):
                await self.call("create", name="New", **limits)
        await self.call("revoke", guest_id="active")
        self.runtime.revoke.assert_awaited_once_with("active")
        await self.call("set_enabled", enabled=False)
        self.runtime.set_enabled.assert_awaited_once_with(False)
        with self.assertRaises(AdminError):
            await self.call("revoke_all", confirm=False)
        self.runtime.revoke_all.assert_not_awaited()
        await self.call("revoke_all", confirm=True)
        self.runtime.revoke_all.assert_awaited_once()

    async def test_unloaded_runtime_rejects_all_operations(self):
        self.runtime.closed = True
        with self.assertRaises(AdminError) as error:
            await self.call("get")
        self.assertEqual(error.exception.code, "not_running")
