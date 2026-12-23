"""Test opener binding, migration, and actual runtime dispatch without a live HA."""
import asyncio
import importlib
import sys
import time
import unittest
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from custom_components.digital_pinpad.openers import (
    bind_legacy_guests, configured_openers, resolve_guest_opener, InvalidOpenerError,
)
from custom_components.digital_pinpad.security import digest_pin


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
        self.assertEqual(data["guests"][0],{"id":"old","digest":"hash","expires":123,"remaining":4,"opener":"lock.front"})
        self.assertFalse(bind_legacy_guests(data,"lock.different"))
        self.assertEqual(resolve_guest_opener(data["guests"][0],("lock.front","cover.garage")),"lock.front")
        self.assertIsNone(resolve_guest_opener(data["guests"][0],("cover.garage",)))
        self.assertIsNone(resolve_guest_opener({"id":"missing"},("cover.garage",)))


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
        self.rt.openers=("lock.front","cover.garage")
        self.rt.entry=SimpleNamespace(data={"door":"lock.front","bell":"button.bell","additional_openers":["cover.garage"]})
        async def executor(fn,*args):
            return fn(*args)
        self.rt.hass=SimpleNamespace(async_add_executor_job=executor,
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

    async def test_each_pin_dispatches_only_assigned_opener(self):
        self.assertTrue(await self.rt.unlock("012345"))
        self.rt.hass.services.async_call.assert_awaited_once_with("lock","unlock",{"entity_id":"lock.front"},blocking=True)
        self.rt.hass.services.async_call.reset_mock()
        self.assertTrue(await self.rt.unlock("654321"))
        self.rt.hass.services.async_call.assert_awaited_once_with("cover","open_cover",{"entity_id":"cover.garage"},blocking=True)
        self.assertEqual(self.rt.data["guests"][1]["remaining"],1)
        self.assertEqual(self.rt.data["log"][-1]["opener"],"cover.garage")
        self.assertEqual(self.rt.hass.bus.async_fire.call_args.args[1]["opener"],"cover.garage")

    async def test_removed_unassigned_expired_and_disabled_fail_closed(self):
        self.assertFalse(await self.rt.unlock("112233"))
        self.assertEqual(self.rt.data["guests"][2]["remaining"],2)
        self.rt.data["guests"][0].pop("opener")
        self.assertFalse(await self.rt.unlock("012345"))
        self.rt.data["guests"][1]["expires"]=time.time()-1
        self.assertFalse(await self.rt.unlock("654321"))
        self.rt.data["enabled"]=False
        self.assertFalse(await self.rt.unlock("112233"))
        self.rt.hass.services.async_call.assert_not_awaited()

    async def test_reassign_preserves_credential_and_limits(self):
        before=self.rt.data["guests"][0].copy()
        await self.rt.set_guest_opener("front","cover.garage")
        self.assertEqual(self.rt.data["guests"][0],{**before,"opener":"cover.garage"})
        self.assertTrue(await self.rt.unlock("012345"))
        self.rt.hass.services.async_call.assert_awaited_once_with("cover","open_cover",{"entity_id":"cover.garage"},blocking=True)
        with self.assertRaises(InvalidOpenerError):
            await self.rt.set_guest_opener("front","button.bell")

    async def test_create_and_bell(self):
        self.assertEqual(await self.rt.create_guest("Extra",7,1,"000123","cover.garage"),"000123")
        self.assertEqual(self.rt.data["guests"][-1]["opener"],"cover.garage")
        with self.assertRaises(InvalidOpenerError):
            await self.rt.create_guest("Wrong",7,1,"000124","button.bell")
        self.assertTrue(await self.rt.ring())
        self.rt.hass.services.async_call.assert_awaited_once_with("button","press",{"entity_id":"button.bell"},blocking=True)
