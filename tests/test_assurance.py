"""Security policy and migration with simulated HA storage and services."""
import time
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as NS
from unittest.mock import Mock

import test_openers
from custom_components.digital_pinpad import assurance as sec
from custom_components.digital_pinpad.admin import AdminError, admin_operation


class PolicyTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await test_openers.RuntimeOpenerTests.asyncSetUp(self)
        self.rt.network = NS(bind="0.0.0.0", network=None)
        self.rt.bell = Mock()

    async def call(self, action, *, fresh=False, **fields):
        msg = dict(action=action, confirm=True, revision=self.rt.data.get("security_revision", 0))
        return await admin_operation(self.rt, {**msg, **fields}, is_admin=True, fresh=fresh)

    async def change(self, *, fresh=False, erase=False, **fields):
        return await self.call("set_policy", policy={**sec.policy(self.rt.data), **fields},
                               fresh=fresh, erase=erase)

    async def test_upgraded_guest_and_irreversible_storage_change(self):
        result = await self.rt.create_guest("Visitor", 0, 0)
        gid = result["guest_id"]
        sec.startup(self.rt.data, {})
        for action in ("reveal", "share"):
            self.assertEqual((await self.call(action, guest_id=gid))["pin"], result["pin"])
        with self.assertRaises(AdminError):
            await self.change(recoverable=False)
        self.assertIn("display_key", self.rt.data)
        await self.change(recoverable=False, erase=True)
        self.assertNotIn("display_key", self.rt.data)
        self.assertFalse(any("display_pin" in g for g in self.rt.data["guests"]))
        self.assertTrue(await self.rt.authorize(result["pin"], "peer", "host"))
        await self.change(recoverable=True)
        with self.assertRaises(AdminError):
            await self.call("share", guest_id=gid)
        await self.rt.edit_guest(gid, {"pin": "003456"})
        self.assertEqual((await self.call("share", guest_id=gid))["pin"], "003456")

    async def test_hash_only_create_and_replace(self):
        self.rt.data = sec.initial_data()
        sec.startup(self.rt.data, {})
        self.assertFalse(sec.policy(self.rt.data)["recoverable"])
        r = await self.rt.create_guest("Visitor", 1, 0, "004321")
        self.assertEqual(r["pin"], "004321")
        await self.call("share_visible", guest_id=r["guest_id"])
        await self.rt.edit_guest(r["guest_id"], {"pin": "000002"})
        self.assertNotIn("display_key", self.rt.data)
        self.assertNotIn("display_pin", self.rt.data["guests"][-1])
        self.assertTrue(await self.rt.authorize("000002", "peer", "host"))
        for action in ("reveal", "share"):
            with self.assertRaises(AdminError):
                await self.call(action, guest_id=r["guest_id"])

    async def test_hold_and_explicit_reenable(self):
        await self.rt.authorize("012345", "peer", "host")
        self.assertTrue(self.rt.sessions)
        await self.call("start_review")
        self.assertFalse(self.rt.sessions)
        self.rt.bell.clear.assert_called_once()
        with self.assertRaises(ValueError):
            await self.rt.set_enabled(True)
        with self.assertRaises(AdminError):
            await self.call("set_enabled", enabled=True)
        self.assertIsNone(await self.rt.authorize("012345", "peer", "host"))
        await self.call("finish_review")
        self.assertFalse(self.rt.data["enabled"])
        await self.rt.set_enabled(True)
        self.assertTrue(await self.rt.authorize("012345", "peer", "host"))

    async def test_startup_policy_and_network_change(self):
        sec.startup(self.rt.data, {})
        self.assertTrue(self.rt.data["enabled"])
        await self.change(startup_hold=True)
        sec.startup(self.rt.data, {"port": 8787})
        self.assertFalse(self.rt.data["enabled"])
        self.assertTrue(sec.report(self.rt)["hold"])
        self.assertIn("network_changed", [e["action"] for e in sec.history(self.rt.data)])

    async def test_stale_review_and_policy(self):
        await self.rt.set_guest_paused("front", True)
        for action in ("finish_review", "set_policy", "start_review"):
            with self.assertRaises(AdminError):
                await self.call(action, revision=0)
            with self.assertRaises(AdminError):
                await self.call(action, confirm=False)

    async def test_non_admin(self):
        for action in ("audit", "start_review", "finish_review", "set_policy", "share_visible"):
            with self.assertRaises(AdminError):
                await admin_operation(self.rt, {"action": action}, is_admin=False, fresh=True)

    async def test_recent_login_enforcement(self):
        gid = (await self.rt.create_guest("Guest", 1, 1))["guest_id"]
        with self.assertRaises(AdminError):
            await self.change(recent_login=True)
        await self.change(fresh=True, recent_login=True)
        for action in ("reveal", "share", "finish_review", "set_policy"):
            with self.assertRaises(AdminError) as err:
                await self.call(action, guest_id=gid)
            self.assertEqual(err.exception.code, "fresh_login")
        self.assertIn("pin", await self.call("reveal", guest_id=gid, fresh=True))
        await self.change(fresh=True, recent_login=False)

    async def test_session_type_and_age(self):
        token = NS(token_type="normal", created_at=datetime.now(timezone.utc))
        conn = NS(user=NS(refresh_tokens={"a": token}), refresh_token_id="a")
        self.assertTrue(sec.recent(conn))
        token.token_type = "long_lived_access_token"
        self.assertFalse(sec.recent(conn))
        token.token_type = "normal"
        token.created_at -= timedelta(minutes=6)
        self.assertFalse(sec.recent(conn))
        conn.refresh_token_id = None
        self.assertFalse(sec.recent(conn))

    async def test_report_and_retention(self):
        self.rt.data["guests"][0]["last_used"] = time.time() - 91 * sec.DAY
        r = sec.report(self.rt)
        self.assertIn("Unused for 90 days", r["grants"][0]["flags"])
        self.assertIn("Access review due", r["warnings"])
        await self.call("finish_review")
        self.assertNotIn("Access review due", sec.report(self.rt)["warnings"])
        await self.change(retention=1, interval=0)
        self.rt.data["audit"].append({"time": time.time()-2*sec.DAY, "action":"share"})
        await sec.prune(self.rt)
        self.assertNotIn("share", [e["action"] for e in self.rt.data["audit"]])
        for bad in (0, 366, True, 2.1):
            with self.assertRaises(AdminError):
                await self.change(retention=bad)

    async def test_audit_minimization(self):
        g = await self.rt.create_guest("Private name", 0, 0, "000111")
        await self.call("reveal", guest_id=g["guest_id"])
        await self.call("share", guest_id=g["guest_id"])
        events = (await self.call("audit"))["events"]
        self.assertEqual([e["action"] for e in events], ["share", "reveal", "created"])
        self.assertTrue(all(set(e) == {"time", "action", "guest_id"} for e in events))
        self.assertNotIn("Private name", repr(events))
        self.assertNotIn("000111", repr(events))

    async def test_storage_failure_leaves_policy_unchanged(self):
        await self.rt.create_guest("Visitor", 1, 1)
        self.rt.store.async_save.side_effect = OSError("test")
        with self.assertRaises(OSError):
            await self.change(recoverable=False, erase=True)
        self.assertTrue(sec.policy(self.rt.data)["recoverable"])
        self.assertIn("display_key", self.rt.data)
