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
            closed=False, write=AsyncMock(), lock=asyncio.Lock(), network=SimpleNamespace(origin="https://door.example.test:8787"),
            qr_png=b"fake image", timezone="Europe/Vienna", status_entity_choices=lambda: [],
            openers=("lock.front", "cover.garage"),
            opener_choices=lambda: [{"id": "lock.front", "name": "Front door"}, {"id": "cover.garage", "name": "Garage"}],
            data={"enabled": True, "salt": "SECRET", "display_key": key, "guests": [
                {"id": "active", "name": "Family", "opener": "lock.front", "expires": None, "remaining": None, "digest": "SECRET",
                 "display_pin": encrypt_display_pin("012345", key)},
                {"id": "legacy", "name": "Legacy", "opener": "cover.garage", "expires": None, "remaining": 1, "digest": "SECRET"},
                {"id": "expired", "name": "Expired", "expires": time.time()-2, "remaining": 3,
                 "digest": "SECRET", "display_pin": encrypt_display_pin("987654", key)},
            ], "log": [{"time": 42, "action": "created", "name": "Family", "pin": "DO NOT RETURN"}]},
            create_guest=AsyncMock(return_value={"pin":"012345","guest_id":"new"}), revoke=AsyncMock(),
            revoke_all=AsyncMock(), set_enabled=AsyncMock(), set_guest_openers=AsyncMock(), set_opener_name=AsyncMock())

    async def call(self, action, **kwargs):
        return await admin_operation(self.runtime, {"action": action, **kwargs}, is_admin=True)

    async def test_non_admin_cannot_read_or_mutate(self):
        for action in ("get", "create", "reveal", "share", "revoke", "revoke_all", "set_enabled", "set_openers", "set_opener_name", "edit", "set_paused", "set_state_source", "clear_limits"):
            with self.assertRaises(AdminError) as error:
                await admin_operation(self.runtime, {"action": action}, is_admin=False)
            self.assertEqual(error.exception.code, "unauthorized")
        self.runtime.create_guest.assert_not_awaited()
        self.runtime.revoke.assert_not_awaited()
        self.runtime.revoke_all.assert_not_awaited()
        self.runtime.set_enabled.assert_not_awaited()
        self.runtime.set_guest_openers.assert_not_awaited()

    async def test_list_has_no_secrets_and_retains_expired(self):
        result = await self.call("get")
        self.assertEqual([x["id"] for x in result["guests"]], ["active", "legacy", "expired"])
        self.assertFalse(result["guests"][2]["active"])
        self.assertTrue(result["guests"][0]["recoverable"])
        self.assertFalse(result["guests"][1]["recoverable"])
        for secret in ("display_key", "display_pin", "digest", "salt", "012345", "DO NOT RETURN", "SECRET"):
            self.assertNotIn(secret, str(result))

    async def test_masked_share_checks_current_grant(self):
        result = await self.call("share", guest_id="active")
        self.assertEqual(result["id"], "active")
        self.assertEqual(result["pin"], "012345")
        self.assertEqual(result["openers"], ["lock.front"])
        self.assertNotIn("digest", result)
        for key in ("expired", "legacy", "unknown"):
            with self.assertRaises(AdminError):
                await self.call("share", guest_id=key)
        guest = self.runtime.data["guests"][0]
        for change in ({"paused": True}, {"remaining": 0}, {"opener":"lock.removed"}):
            self.runtime.data["guests"][0] = {**guest, **change}
            with self.assertRaises(AdminError):
                await self.call("share", guest_id="active")

    async def test_reveal_requires_saved_recoverable_pin(self):
        self.assertEqual(await self.call("reveal", guest_id="active"), {"pin": "012345"})
        self.assertEqual(await self.call("reveal", guest_id="expired"), {"pin": "987654"})
        for id, code in (("legacy", "not_recoverable"), ("missing", "not_found")):
            with self.assertRaises(AdminError) as error:
                await self.call("reveal", guest_id=id)
            self.assertEqual(error.exception.code, code)

    async def test_create_and_mutate(self):
        self.assertEqual(await self.call("create", name="New", days=7, uses=0, pin="012345"), {"pin": "012345","guest_id":"new"})
        self.runtime.create_guest.assert_awaited_once_with("New", 7, 0, "012345", ["lock.front"], None)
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

    async def test_opener_assignment(self):
        state = await self.call("get")
        self.assertEqual(state["default_opener"], "lock.front")
        self.assertEqual(state["guests"][1]["openers"], ["cover.garage"])
        self.assertTrue(state["guests"][0]["opener_configured"])
        self.runtime.data["guests"][0]["opener"] = "lock.removed"
        state = await self.call("get")
        self.assertFalse(state["guests"][0]["opener_configured"])
        self.assertEqual(state["guests"][0]["openers"], ["lock.removed"])
        await self.call("create", name="Garage guest", days=7, uses=0, pin="012345", openers=["cover.garage"])
        self.runtime.create_guest.assert_awaited_once_with("Garage guest", 7, 0, "012345", ["cover.garage"], None)
        with self.assertRaises(AdminError):
            await self.call("create", name="Bad target", days=7, uses=0, openers=["button.bell"])
        for kwargs in ({"guest_id":"active", "openers":["cover.garage"], "confirm":False},
                       {"guest_id":"active", "openers":["script.unconfigured"], "confirm":True}):
            with self.assertRaises(AdminError):
                await self.call("set_openers", **kwargs)
        self.runtime.set_guest_openers.assert_not_awaited()
        await self.call("set_openers", guest_id="active", openers=["cover.garage"], confirm=True)
        self.runtime.set_guest_openers.assert_awaited_once_with("active", ["cover.garage"])

    async def test_unloaded_runtime_rejects_all_operations(self):
        self.runtime.closed = True
        with self.assertRaises(AdminError) as error:
            await self.call("get")
        self.assertEqual(error.exception.code, "not_running")

    async def test_admin_sets_multiple_and_display_name(self):
        await self.call("create",name="Both",days=0,uses=2,openers=["lock.front","cover.garage"])
        self.runtime.create_guest.assert_awaited_once_with("Both",0,2,"",["lock.front","cover.garage"], None)
        await self.call("set_openers",guest_id="active",openers=["lock.front","cover.garage"],confirm=True)
        self.runtime.set_guest_openers.assert_awaited_once_with("active",["lock.front","cover.garage"])
        await self.call("set_opener_name",opener="lock.front",name="Haustüre")
        self.runtime.set_opener_name.assert_awaited_once_with("lock.front","Haustüre")
        with self.assertRaises(AdminError):
            await self.call("create",name="None",days=0,uses=0,openers=[])

    async def test_rejected_pin_activity_is_admin_only_and_generic(self):
        self.runtime.data["log"].append({"time":43,"action":"invalid_pin","name":"Unknown or inactive PIN"})
        result=await self.call("get")
        self.assertEqual(result["activity"][0],{"time":43,"action":"invalid_pin","name":"Unknown or inactive PIN","opener":None,"openers":[]})
        with self.assertRaises(AdminError):
            await admin_operation(self.runtime,{"action":"get"},is_admin=False)
