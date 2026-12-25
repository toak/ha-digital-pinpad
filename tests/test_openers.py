"""Test opener binding, migration, and actual runtime dispatch without a live HA."""
import asyncio
import importlib
import sys
import time
import unittest
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from custom_components.digital_pinpad.openers import (
    bind_legacy_guests, configured_openers, resolve_guest_openers, validate_assignment, InvalidOpenerError,
)
from custom_components.digital_pinpad.security import digest_pin
from custom_components.digital_pinpad import certificates  # Load X.509 once, outside temporary HA module shims.


class OpenerTests(unittest.TestCase):
    def test_validate_opener_config(self):
        config = {"door":"lock.front", "bell":"script.bell", "additional_openers":["cover.garage", "button.side"]}
        self.assertEqual(configured_openers(config), ("lock.front", "cover.garage", "button.side"))
        self.assertEqual(configured_openers({"door":"lock.front","bell":"script.bell"}), ("lock.front",))
        for extra in (["lock.front"], ["script.bell"], ["switch.light"], ["cover.garage","cover.garage"], "cover.garage", [None], ["cover..garage"]):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                configured_openers({**config, "additional_openers":extra})
        with self.assertRaises(ValueError):
            configured_openers({**config, "door":"script.bell"})

    def test_bind_legacy_once_fail_closed_on_removal(self):
        data = {"guests":[{"id":"old","digest":"hash","expires":123,"remaining":4},
                           {"id":"new","opener":"cover.garage","remaining":None}]}
        self.assertTrue(bind_legacy_guests(data,"lock.front"))
        self.assertEqual(data["guests"][0],{"id":"old","digest":"hash","expires":123,"remaining":4,"opener":"lock.front","openers":["lock.front"]})
        self.assertFalse(bind_legacy_guests(data,"lock.different"))
        self.assertEqual(resolve_guest_openers(data["guests"][0],("lock.front","cover.garage")),("lock.front",))
        self.assertEqual(resolve_guest_openers(data["guests"][0],("cover.garage",)),())
        self.assertEqual(resolve_guest_openers({"id":"missing"},("cover.garage",)),())


def import_runtime():
    """Only HA import shims; dispatch, storage mutations and PIN checks are real."""
    mods={name:ModuleType(name) for name in ("homeassistant","homeassistant.helpers",
        "homeassistant.helpers.storage","homeassistant.const","homeassistant.exceptions")}
    mods["homeassistant.helpers.storage"].Store=Mock()
    mods["homeassistant.const"].EVENT_HOMEASSISTANT_STOP="stop"
    mods["homeassistant.exceptions"].ConfigEntryNotReady=type("ConfigEntryNotReady",(Exception,),{})
    with patch.dict(sys.modules, mods):
        return importlib.import_module("custom_components.digital_pinpad.runtime").DigitalPinpad


class MigrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_persist_legacy_binding_before_version_update(self):
        from custom_components.digital_pinpad import async_migrate_entry
        initial={"guests":[{"id":"old","digest":"hash","expires":123,"remaining":4}]}
        entry=SimpleNamespace(version=1,entry_id="test",data={"door":"lock.front","bell":"button.bell"})
        store=SimpleNamespace(async_load=AsyncMock(return_value=initial), async_save=AsyncMock())
        module=ModuleType("homeassistant.helpers.storage")
        module.Store=Mock(return_value=store)
        def update(item, **kwargs):
            self.assertEqual(store.async_save.await_count,1)
            item.version=kwargs["version"]
        hass=SimpleNamespace(config_entries=SimpleNamespace(async_update_entry=Mock(side_effect=update)))
        with patch.dict(sys.modules,{"homeassistant.helpers.storage":module}):
            self.assertTrue(await async_migrate_entry(hass,entry))
            self.assertEqual(entry.version,2)
            self.assertTrue(await async_migrate_entry(hass,entry))
        store.async_save.assert_awaited_once()
        self.assertEqual(initial["guests"][0]["opener"],"lock.front")

class RuntimeOpenerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        cls=import_runtime()
        self.rt=cls.__new__(cls)
        self.rt.lock=asyncio.Lock()
        self.rt.closed=False
        self.rt.sessions={}
        self.rt.notification_targets=()
        self.rt.notification_language="en"
        self.rt.notify_invalid_pin=False
        self.rt.notification_tasks=set()
        self.rt.openers=("lock.front","cover.garage")
        self.rt.entry=SimpleNamespace(data={"door":"lock.front","bell":"button.bell","additional_openers":["cover.garage"]})
        async def executor(fn,*args):
            return fn(*args)
        self.rt.hass=SimpleNamespace(async_add_executor_job=executor, async_create_task=asyncio.create_task,
            services=SimpleNamespace(has_service=Mock(return_value=True),async_call=AsyncMock()),
            states=SimpleNamespace(get=Mock(return_value=SimpleNamespace(state="ready",attributes={}))),
            bus=SimpleNamespace(async_fire=Mock()))
        self.rt.store=SimpleNamespace(async_save=AsyncMock())
        salt="aa"*32
        self.rt.data={"enabled":True,"salt":salt,"guests":[
            {"id":"front","name":"Front","digest":digest_pin("012345",salt),"expires":None,"remaining":2,"opener":"lock.front"},
            {"id":"garage","name":"Garage","digest":digest_pin("654321",salt),"expires":None,"remaining":2,"opener":"cover.garage"},
            {"id":"removed","name":"Removed","digest":digest_pin("112233",salt),"expires":None,"remaining":2,"opener":"lock.removed"}
        ],"log":[]}

    async def open_pin(self, pin, opener=None):
        auth=await self.rt.authorize(pin,"127.0.0.1","example:8787")
        if not auth:
            return False
        target=opener or auth["openers"][0]["id"]
        result=await self.rt.unlock(auth["token"],target,"127.0.0.1","example:8787")
        return bool(result and result["ok"])

    async def test_each_pin_dispatches_only_assigned_opener(self):
        self.assertTrue(await self.open_pin("012345"))
        self.rt.hass.services.async_call.assert_awaited_once_with("lock","unlock",{"entity_id":"lock.front"},blocking=True)
        self.rt.hass.services.async_call.reset_mock()
        self.assertTrue(await self.open_pin("654321"))
        self.rt.hass.services.async_call.assert_awaited_once_with("cover","open_cover",{"entity_id":"cover.garage"},blocking=True)
        self.assertEqual(self.rt.data["guests"][1]["remaining"],1)
        self.assertEqual(self.rt.data["log"][-1]["opener"],"cover.garage")
        self.assertEqual(self.rt.hass.bus.async_fire.call_args.args[1]["opener"],"cover.garage")

    async def test_removed_unassigned_expired_and_disabled_fail_closed(self):
        self.assertFalse(await self.open_pin("112233"))
        self.assertEqual(self.rt.data["guests"][2]["remaining"],2)
        self.rt.data["guests"][0].pop("opener")
        self.assertFalse(await self.open_pin("012345"))
        self.rt.data["guests"][1]["expires"]=time.time()-1
        self.assertFalse(await self.open_pin("654321"))
        self.rt.data["enabled"]=False
        self.assertFalse(await self.open_pin("112233"))
        self.rt.hass.services.async_call.assert_not_awaited()

    async def test_reassign_preserves_credential_and_limits(self):
        before=self.rt.data["guests"][0].copy()
        await self.rt.set_guest_openers("front",["cover.garage"])
        self.assertEqual(self.rt.data["guests"][0],{**before,"opener":"cover.garage","openers":["cover.garage"]})
        self.assertTrue(await self.open_pin("012345"))
        self.rt.hass.services.async_call.assert_awaited_once_with("cover","open_cover",{"entity_id":"cover.garage"},blocking=True)
        with self.assertRaises(InvalidOpenerError):
            await self.rt.set_guest_openers("front",["button.bell"])

    async def test_create_and_bell(self):
        self.assertEqual((await self.rt.create_guest("Extra",7,1,"000123",["cover.garage"]))["pin"],"000123")
        self.assertEqual(self.rt.data["guests"][-1]["opener"],"cover.garage")
        with self.assertRaises(InvalidOpenerError):
            await self.rt.create_guest("Wrong",7,1,"000124",["button.bell"])
        self.assertTrue(await self.rt.ring())
        self.rt.hass.services.async_call.assert_awaited_once_with("button","press",{"entity_id":"button.bell"},blocking=True)

    async def test_multi_session_rechecks_permissions_and_consumes_shared_limit(self):
        await self.rt.set_guest_openers("front",["lock.front","cover.garage"])
        await self.rt.set_opener_name("lock.front","Haustüre")
        await self.rt.set_opener_name("cover.garage","Garage")
        auth=await self.rt.authorize("012345","peer","host")
        self.assertEqual(auth["openers"],[{"id":"lock.front","name":"Haustüre","state":"unknown","can_open":True},{"id":"cover.garage","name":"Garage","state":"unknown","can_open":True}])
        self.rt.hass.services.async_call.assert_not_awaited()
        self.assertEqual(self.rt.data["guests"][0]["remaining"],2)
        token=auth["token"]
        for target,peer,host in [("button.bell","peer","host"),("lock.front","other","host"),("lock.front","peer","other")]:
            self.assertIsNone(await self.rt.unlock(token,target,peer,host))
        self.rt.hass.services.async_call.assert_not_awaited()
        first=await self.rt.unlock(token,"lock.front","peer","host")
        self.assertTrue(first["ok"])
        self.assertEqual([(o["id"],o["can_open"]) for o in first["openers"]],[("lock.front",False),("cover.garage",True)])
        self.assertIsNone(await self.rt.unlock(token,"lock.front","peer","host"))
        self.assertTrue((await self.rt.unlock(token,"cover.garage","peer","host"))["ok"])
        self.assertEqual(self.rt.data["guests"][0]["remaining"],0)
        self.assertIsNone(await self.rt.unlock(token,"cover.garage","peer","host"))
        self.assertIsNone(await self.rt.authorize("012345","peer","host"))
        self.assertEqual(self.rt.hass.services.async_call.await_count,2)

    async def test_session_invalidated_by_changes_and_revocation(self):
        for mutation in ("permission","disable","expired","removed","revoked"):
            self.rt.data["enabled"]=True
            if mutation=="permission":
                auth=await self.rt.authorize("012345","peer","host")
                await self.rt.set_guest_openers("front",["cover.garage"])
                await self.rt.set_guest_openers("front",["lock.front"])
            elif mutation=="disable":
                auth=await self.rt.authorize("012345","peer","host")
                await self.rt.set_enabled(False)
                await self.rt.set_enabled(True)
            elif mutation=="expired":
                auth=await self.rt.authorize("012345","peer","host")
                self.rt.sessions[auth["token"]]["expires"]=0
            elif mutation=="removed":
                auth=await self.rt.authorize("012345","peer","host")
                self.rt.openers=("cover.garage",)
            else:
                self.rt.openers=("lock.front","cover.garage")
                auth=await self.rt.authorize("012345","peer","host")
                await self.rt.revoke("front")
            self.assertIsNone(await self.rt.unlock(auth["token"],"lock.front","peer","host"))
        self.rt.hass.services.async_call.assert_not_awaited()

    async def test_alias_validation_and_reset(self):
        await self.rt.set_opener_name("lock.front","  Haustüre  ")
        self.assertEqual(self.rt.opener_name("lock.front"),"Haustüre")
        await self.rt.set_opener_name("lock.front","")
        self.assertEqual(self.rt.opener_name("lock.front"),"lock.front")
        with self.assertRaises(ValueError):
            await self.rt.set_opener_name("lock.front","x"*81)
        with self.assertRaises(InvalidOpenerError):
            await self.rt.set_opener_name("button.bell","Bell")

    async def test_validate_selections(self):
        for invalid in ([],["lock.front","lock.front"],["button.bell"],"lock.front",[{}],None):
            with self.assertRaises(InvalidOpenerError):
                validate_assignment(invalid,self.rt.openers)
        self.assertEqual(validate_assignment(["cover.garage","lock.front"], self.rt.openers),self.rt.openers)

    async def test_no_access_to_other_opener_or_repeated_concurrent_use(self):
        auth=await self.rt.authorize("012345","peer","host")
        self.assertEqual([o["id"] for o in auth["openers"]],["lock.front"])
        self.assertIsNone(await self.rt.unlock(auth["token"],"cover.garage","peer","host"))
        outcomes=await asyncio.gather(*[self.rt.unlock(auth["token"],"lock.front","peer","host") for _ in range(2)])
        self.assertEqual(sum(bool(x and x["ok"]) for x in outcomes),1)
        self.rt.hass.services.async_call.assert_awaited_once()

    async def test_removed_one_of_multiple_does_not_grant_other_targets(self):
        await self.rt.set_guest_openers("front",["lock.front","cover.garage"])
        self.rt.openers=("lock.front","button.side")
        auth=await self.rt.authorize("012345","peer","host")
        self.assertEqual([o["id"] for o in auth["openers"]],["lock.front"])
        self.assertIsNone(await self.rt.unlock(auth["token"],"button.side","peer","host"))
        self.assertIsNone(await self.rt.unlock(auth["token"],"cover.garage","peer","host"))
        self.rt.hass.services.async_call.assert_not_awaited()

    async def test_notifications_only_for_consumed_pin_usage(self):
        self.rt.notification_targets=("notify.phone_one","notify.phone_two")
        await self.rt.set_guest_openers("front",["lock.front","cover.garage"])
        await self.rt.set_opener_name("lock.front","Haustüre")
        await self.rt.set_opener_name("cover.garage","Garage")
        self.assertIsNone(await self.rt.authorize("999999","peer","host"))
        auth=await self.rt.authorize("012345","peer","host")
        self.assertFalse(self.rt.notification_tasks)
        self.assertIsNone(await self.rt.unlock(auth["token"],"button.bell","peer","host"))
        self.assertFalse(self.rt.notification_tasks)
        await self.rt.ring()
        self.assertFalse(self.rt.notification_tasks)
        self.assertTrue((await self.rt.unlock(auth["token"],"lock.front","peer","host"))["ok"])
        self.assertIsNone(await self.rt.unlock(auth["token"],"lock.front","peer","host"))
        self.assertTrue((await self.rt.unlock(auth["token"],"cover.garage","peer","host"))["ok"])
        await asyncio.gather(*tuple(self.rt.notification_tasks))
        sends=[call for call in self.rt.hass.services.async_call.await_args_list if call.args[:2]==("notify","send_message")]
        self.assertEqual(len(sends),4)
        self.assertEqual({call.kwargs["target"]["entity_id"] for call in sends},{"notify.phone_one","notify.phone_two"})
        self.assertEqual({call.args[2]["message"] for call in sends},{"Front used a PIN to request opening: Haustüre.","Front used a PIN to request opening: Garage."})
        self.assertTrue(all(call.args[2]["title"]=="Digital PIN Pad" for call in sends))
        self.assertTrue(all("012345" not in repr(call) and auth["token"] not in repr(call) for call in sends))

    async def test_notification_failure_or_slow_delivery_does_not_block_opener(self):
        self.rt.notification_targets=("notify.bad","notify.slow")
        run=asyncio.Event()
        async def service(domain, action, data, **kwargs):
            if domain=="notify":
                if kwargs["target"]["entity_id"]=="notify.bad":
                    raise RuntimeError("notification failed")
                await run.wait()
        self.rt.hass.services.async_call.side_effect=service
        with self.assertLogs("custom_components.digital_pinpad.notifications",level="WARNING"):
            self.assertTrue(await asyncio.wait_for(self.open_pin("012345"),timeout=1))
            self.assertEqual(self.rt.data["guests"][0]["remaining"],1)
            self.assertTrue(self.rt.notification_tasks)
            run.set()
            await asyncio.gather(*tuple(self.rt.notification_tasks))

    async def test_failed_dispatch_still_notifies_about_admitted_use(self):
        self.rt.notification_targets=("notify.phone",)
        self.rt.hass.services.has_service.side_effect=lambda domain, service: domain=="notify"
        self.assertFalse(await self.open_pin("012345"))
        self.assertEqual(self.rt.data["guests"][0]["remaining"],1)
        await asyncio.gather(*tuple(self.rt.notification_tasks))
        self.rt.hass.services.async_call.assert_awaited_once_with("notify","send_message",{
            "title":"Digital PIN Pad","message":"Front used a PIN to request opening: lock.front."
        },target={"entity_id":"notify.phone"},blocking=True)

    async def test_invalid_pin_alerts_are_opt_in_and_never_open(self):
        self.rt.notification_targets=("notify.phone_one","notify.phone_two")
        self.assertIsNone(await self.rt.authorize("999999","peer","host"))
        self.assertFalse(self.rt.notification_tasks)
        self.rt.notify_invalid_pin=True
        self.assertIsNone(await self.rt.authorize("999999","peer","host"))
        await asyncio.gather(*tuple(self.rt.notification_tasks))
        sends=self.rt.hass.services.async_call.await_args_list
        self.assertEqual(len(sends),2)
        for call in sends:
            self.assertEqual(call.args[:2],("notify","send_message"))
            self.assertEqual(call.args[2],{
                "title":"Digital PIN Pad – Invalid PIN",
                "message":"An invalid or expired PIN was entered on the Digital PIN Pad."
            })
            self.assertNotIn("999999",repr(call))
        self.assertEqual({c.kwargs["target"]["entity_id"] for c in sends},
                         {"notify.phone_one","notify.phone_two"})
        self.assertEqual(self.rt.data["guests"][0]["remaining"],2)
        self.assertEqual(self.rt.store.async_save.await_count,2)
        self.assertEqual([item["action"] for item in self.rt.data["log"]],["invalid_pin","invalid_pin"])
        for item in self.rt.data["log"]:
            self.assertEqual(set(item),{"time","name","action"})
            self.assertEqual(item["name"],"Unknown or inactive PIN")
            self.assertNotIn("999999",repr(item))

    async def test_expired_exhausted_and_known_valid_pin_alert_behaviour(self):
        self.rt.notification_targets=("notify.phone",)
        self.rt.notify_invalid_pin=True
        self.rt.data["guests"][0]["expires"]=time.time()-1
        self.rt.data["guests"][1]["remaining"]=0
        self.assertIsNone(await self.rt.authorize("012345","peer","host"))
        self.assertIsNone(await self.rt.authorize("654321","peer","host"))
        await asyncio.gather(*tuple(self.rt.notification_tasks))
        self.assertEqual(self.rt.hass.services.async_call.await_count,2)
        self.rt.data["guests"][0]["expires"]=None
        self.assertIsNotNone(await self.rt.authorize("012345","peer","host"))
        self.assertFalse(self.rt.notification_tasks)
        # A PIN with a removed opener is not necessarily a wrong credential.
        self.assertIsNone(await self.rt.authorize("112233","peer","host"))
        self.assertFalse(self.rt.notification_tasks)
        self.rt.data["enabled"]=False
        self.assertIsNone(await self.rt.authorize("999999","peer","host"))
        self.assertFalse(self.rt.notification_tasks)

    async def test_invalid_pin_alert_no_recipients(self):
        self.rt.notify_invalid_pin=True
        self.assertIsNone(await self.rt.authorize("999999","peer","host"))
        self.assertFalse(self.rt.notification_tasks)
        self.rt.hass.services.async_call.assert_not_awaited()

    async def test_invalid_pin_notification_enqueue_failure_still_rejects(self):
        self.rt.notification_targets=("notify.phone",)
        self.rt.notify_invalid_pin=True
        self.rt.hass.async_create_task=Mock(side_effect=RuntimeError("Scheduler unavailable"))
        with self.assertLogs("custom_components.digital_pinpad.runtime",level="WARNING"):
            self.assertIsNone(await self.rt.authorize("999999","peer","host"))
        self.rt.hass.services.async_call.assert_not_awaited()

    async def test_invalid_pin_log_independent_of_notification_and_bounded(self):
        from custom_components.digital_pinpad.const import MAX_LOG
        self.rt.data["log"]=[{"time":i,"action":"created","name":"Admin"} for i in range(MAX_LOG)]
        self.assertIsNone(await self.rt.authorize("999999","peer","host"))
        self.assertEqual(len(self.rt.data["log"]),MAX_LOG)
        item=self.rt.data["log"][-1]
        self.assertEqual(item["action"],"invalid_pin")
        self.assertEqual(item["name"],"Unknown or inactive PIN")
        self.assertEqual(set(item),{"time","action","name"})
        saved=self.rt.store.async_save.await_args.args[0]
        self.assertEqual(saved["log"][-1],item)
        self.rt.hass.services.async_call.assert_not_awaited()
        self.assertFalse(self.rt.notification_tasks)

    async def test_invalid_pin_log_storage_failure_still_rejects(self):
        self.rt.store.async_save.side_effect=OSError("Disk unavailable")
        with self.assertLogs("custom_components.digital_pinpad.runtime",level="WARNING"):
            self.assertIsNone(await self.rt.authorize("999999","peer","host"))
        self.assertEqual(self.rt.data["log"][-1]["action"],"invalid_pin")
        self.rt.hass.services.async_call.assert_not_awaited()

    async def test_edit_pause_and_schedule_invalidate_sessions(self):
        auth=await self.rt.authorize("012345","peer","host")
        await self.rt.set_guest_paused("front",True)
        self.assertIsNone(await self.rt.unlock(auth["token"],"lock.front","peer","host"))
        self.assertIsNone(await self.rt.authorize("012345","peer","host"))
        await self.rt.set_guest_paused("front",False)
        auth=await self.rt.authorize("012345","peer","host")
        await self.rt.edit_guest("front",{"name":"Edited","pin":"123456","days":0,"uses":1})
        self.assertIsNone(await self.rt.unlock(auth["token"],"lock.front","peer","host"))
        self.assertIsNone(await self.rt.authorize("012345","peer","host"))
        auth=await self.rt.authorize("123456","peer","host")
        self.assertIsNotNone(auth)
        # Simulate the access window ending while a selection is open.
        with patch("custom_components.digital_pinpad.runtime.within_schedule",return_value=False):
            self.assertIsNone(await self.rt.unlock(auth["token"],"lock.front","peer","host"))
        self.rt.hass.services.async_call.assert_not_awaited()

    async def test_status_after_last_use_does_not_allow_new_opening(self):
        self.rt.data["guests"][1]["remaining"]=1
        self.rt.hass.states.get.return_value.state="closed"
        auth=await self.rt.authorize("654321","peer","host")
        token=auth["token"]
        self.assertEqual(auth["openers"][0]["state"],"closed")
        self.assertTrue((await self.rt.unlock(token,"cover.garage","peer","host"))["ok"])
        self.rt.hass.states.get.return_value.state="opening"
        self.rt.sessions[token]["expires"]=0
        self.assertEqual(await self.rt.session_status(token,"peer","host"),
                         [{"id":"cover.garage","name":"cover.garage","state":"opening","can_open":False}])
        self.rt.hass.states.get.return_value.state="open"
        self.assertEqual((await self.rt.session_status(token,"peer","host"))[0]["state"],"open")
        self.assertIsNone(await self.rt.session_status(token,"wrong","host"))
        self.assertIsNone(await self.rt.session_status(token,"peer","wrong"))
        self.assertIsNone(await self.rt.unlock(token,"cover.garage","peer","host"))
        self.rt.hass.services.async_call.assert_awaited_once()
        await self.rt.revoke("garage")
        self.assertIsNone(await self.rt.session_status(token,"peer","host"))

    async def test_future_access_and_statistics(self):
        auth=await self.rt.authorize("012345","peer","host")
        self.assertEqual(auth["greeting"],"")
        self.rt.notification_targets=("notify.phone",)
        await self.rt.edit_guest("front",{"starts":"2099-12-25T12:00","days":1,"notify_usage":False,"greet":True})
        guest=self.rt.data["guests"][0]
        self.assertEqual(guest["expires"]-guest["starts"],86400)
        self.assertIsNone(await self.rt.authorize("012345","peer","host"))
        self.assertEqual(self.rt.data["failed_count"],1)
        self.assertIsNone(await self.rt.unlock(auth["token"],"lock.front","peer","host"))
        await self.rt.edit_guest("front",{"starts":"","days":1})
        auth=await self.rt.authorize("012345","peer","host")
        self.assertEqual(auth["greeting"],"Front")
        self.assertTrue((await self.rt.unlock(auth["token"],"lock.front","peer","host"))["ok"])
        self.assertFalse(self.rt.notification_tasks)
        self.assertEqual(self.rt.data["guests"][0]["use_count"],1)
        self.assertEqual(self.rt.data["last_used"],self.rt.data["guests"][0]["last_used"])
        self.assertEqual(self.rt.data["log"][-1]["guest_id"],"front")
        self.assertNotIn("012345",repr(self.rt.data["log"]))

    async def test_admin_create_form_to_storage(self):
        import json, shutil, subprocess
        from pathlib import Path
        from custom_components.digital_pinpad.admin import admin_operation, AdminError
        if not shutil.which("node"):
            self.skipTest("node required for panel submission")
        messages=json.loads(subprocess.check_output(["node",str(Path(__file__).with_name("test_create_form.cjs"))]))
        self.rt.openers += ("button.gate",)
        self.rt.hass.config=SimpleNamespace(time_zone="Europe/Vienna")
        for msg in messages:
            result=await admin_operation(self.rt,msg,is_admin=True)
            saved=self.rt.store.async_save.await_args.args[0]["guests"][-1]
            self.assertEqual(saved["id"],result["guest_id"])
            self.assertEqual(saved["name"],msg["name"])
            self.assertEqual(saved["openers"],msg["openers"])
            self.assertEqual(saved["digest"],digest_pin(result["pin"],self.rt.data["salt"]))
            self.assertEqual(saved["schedule"],msg.get("schedule"))
            if msg["name"]=="Anna":
                self.assertEqual(result["pin"],"001234")
                self.assertEqual(saved["openers"],list(self.rt.openers))
                self.assertTrue(saved["notify_usage"])
                original=saved["id"]
                self.assertIsNone(saved["expires"])
                self.assertIsNone(saved["remaining"])
            else:
                self.assertEqual(saved["expires"]-saved["starts"],7*86400)
                self.assertEqual(saved["remaining"],2)
        with self.assertRaises(AdminError) as err:
            await admin_operation(self.rt,messages[0],is_admin=True)
        self.assertEqual(err.exception.code,"duplicate_pin")
        self.assertIn(f"[{original}]",str(err.exception))
        self.assertNotIn("001234",str(err.exception))
        self.assertEqual(self.rt.store.async_save.await_count,2)
        self.rt.hass.services.async_call.assert_not_awaited()

    async def test_duplicate_and_edit_cannot_silently_replace_pin(self):
        from copy import deepcopy
        from custom_components.digital_pinpad.admin import admin_operation, AdminError
        async def send(action, **fields):
            return await admin_operation(self.rt,dict(action=action,**fields),is_admin=True)

        await send("create",name="Owner",days=0,uses=0,pin="001234")
        owner=deepcopy(self.rt.data["guests"][-1])
        key=owner["id"]
        await send("set_paused",guest_id=key,confirm=True,paused=True)
        for action,fields,code in [
            ("create",dict(name="Second",days=0,uses=0,pin="001234"),"duplicate_pin"),
            ("edit",dict(guest_id=key,confirm=True,pin="543210"),"confirmation_required"),
        ]:
            before=deepcopy(self.rt.data)
            with self.assertRaises(AdminError) as err:
                await send(action,**fields)
            self.assertEqual(err.exception.code,code)
            self.assertEqual(self.rt.data,before)
        await send("edit",guest_id=key,confirm=True,uses=0,name="Renamed")
        self.assertEqual((await send("reveal",guest_id=key))["pin"],"001234")
        self.assertEqual(self.rt.data["guests"][-1]["digest"],owner["digest"])
        await send("edit",guest_id=key,confirm=True,replace_pin=True,pin="543210")
        self.assertEqual((await send("reveal",guest_id=key))["pin"],"543210")
        self.assertEqual(self.rt.data["log"][-1]["action"],"pin_replaced")
        self.assertNotIn("543210",repr(self.rt.data["log"]))
        self.rt.hass.services.async_call.assert_not_awaited()
