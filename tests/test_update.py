"""Defensive checks of the new controls. No connection to a real opener."""
import asyncio
import copy
import tempfile
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch
from datetime import datetime
from zoneinfo import ZoneInfo
from custom_components.digital_pinpad.doorbell import Doorbell, quiet_now
from custom_components.digital_pinpad.features import start_time, check_range
from custom_components.digital_pinpad.security import eligible
from custom_components.digital_pinpad.branding import prepare_brand


class UpdateTests(IsolatedAsyncioTestCase):
    def setUp(self):
        self.cfg = {"bell":"script.chime","bell_opener":"lock.front","bell_phones":["a","b"],
                    "bell_users":{"a":"alice","b":"bob"}}
        self.hass = NS(bus=NS(async_listen=Mock(return_value=Mock())),
                       services=NS(async_call=AsyncMock()),
                       auth=NS(async_get_user=AsyncMock(return_value=NS(is_active=True,name="Admin"))))
        self.rt = NS(hass=self.hass, data={"enabled":True},lock=asyncio.Lock(),closed=False,
                     timezone="Europe/Vienna",notification_language="de",openers=("lock.front",),
                     entry=NS(data=self.cfg), opener_name=lambda op:"Haustüre",dispatch=AsyncMock(return_value=True),
                     write=AsyncMock(),append_log=Mock())
        self.devices={"a":("mobile_app_a","alice","A"),"b":("mobile_app_b","bob","B")}
        phones=patch("custom_components.digital_pinpad.doorbell.phones",return_value=self.devices)
        phones.start()
        self.addCleanup(phones.stop)
        self.bell=Doorbell(self.rt)
        self.addCleanup(self.bell.close)

    def event(self,token,uid):
        return NS(data={"action":token},context=NS(user_id=uid))

    async def test_only_one_approval_across_two_phones(self):
        self.assertTrue(await self.bell.ring())
        self.rt.dispatch.assert_awaited_once()
        self.rt.dispatch.reset_mock()
        a,b=[c.args[2]["data"]["actions"][0] for c in self.hass.services.async_call.await_args_list]
        self.assertTrue(a["authenticationRequired"])
        self.assertNotEqual(a["action"],b["action"])
        await self.bell.respond(self.event(a["action"],"bob"))
        await self.bell.respond(self.event(a["action"],None))
        self.rt.dispatch.assert_not_awaited()
        await asyncio.gather(self.bell.respond(self.event(a["action"],"alice")),
                             self.bell.respond(self.event(b["action"],"bob")))
        await self.bell.respond(self.event(a["action"],"alice"))
        self.rt.dispatch.assert_awaited_once()
        self.assertEqual(self.rt.dispatch.await_args.args[0],"lock.front")
        self.assertFalse(self.bell.pending)

    async def test_expired_superseded_disabled_or_unlinked(self):
        for reason in ("expired","superseded","disabled","unlinked","closed","inactive","changed"):
            self.rt.closed=False
            self.rt.data["enabled"]=True
            self.devices["a"]=("mobile_app_a","alice","A")
            self.hass.auth.async_get_user.return_value.is_active=True
            self.cfg["bell_opener"]="lock.front"
            await self.bell.ring()
            token=next(iter(self.bell.pending))
            if reason=="expired": self.bell.pending[token]=(0,*self.bell.pending[token][1:])
            if reason=="superseded": await self.bell.ring()
            if reason=="disabled": self.rt.data["enabled"]=False
            if reason=="unlinked": self.devices.pop("a")
            if reason=="closed": self.rt.closed=True
            if reason=="inactive": self.hass.auth.async_get_user.return_value.is_active=False
            if reason=="changed": self.cfg["bell_opener"]="cover.other"
            self.rt.dispatch.reset_mock()
            await self.bell.respond(self.event(token,"alice"))
            self.rt.dispatch.assert_not_awaited()

    async def test_quiet_and_notification_only(self):
        self.cfg["bell_opener"]=""
        with patch("custom_components.digital_pinpad.doorbell.quiet_now",return_value=True):
            self.assertTrue(await self.bell.ring())
            self.rt.dispatch.assert_not_awaited()
            self.assertFalse(self.bell.pending)
            self.cfg["quiet_bell"]="script.quiet"
            self.assertTrue(await self.bell.ring())
            self.assertEqual(self.rt.dispatch.await_args.args[0],"script.quiet")

    def test_quiet_boundaries(self):
        cfg={"quiet_enabled":True,"quiet_start":"21:00","quiet_end":"07:00"}
        with patch("custom_components.digital_pinpad.doorbell.datetime") as clock:
            for t,expected in [("20:59",False),("21:00",True),("06:59",True),("07:00",False)]:
                clock.now.return_value.strftime.return_value=t
                self.assertEqual(quiet_now(cfg,"Europe/Vienna"),expected)

    def test_local_start_dst_and_expiry(self):
        zone="Europe/Vienna"
        start=start_time("2026-12-25T13:00",zone)
        self.assertEqual(datetime.fromtimestamp(start,ZoneInfo("UTC")).hour,12)
        guest={"starts":start,"expires":start+100,"remaining":None}
        self.assertFalse(eligible(guest,start-1))
        self.assertTrue(eligible(guest,start))
        self.assertFalse(eligible(guest,start+100))
        with self.assertRaises(ValueError): check_range(dict(guest,expires=start))
        for bad in ["2026-03-29T02:30","2026-10-25T02:30","invalid"]:
            with self.assertRaises(ValueError): start_time(bad,zone)

    def test_brand(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(ValueError): prepare_brand({"guest_color":"red;foo"},root)
            with self.assertRaises(ValueError): prepare_brand({"custom_logo":True},root)
            default=prepare_brand({},root)
            logo=Path(root)/"digital_pinpad_logo.png"
            logo.write_bytes(default[2][512])
            result=prepare_brand({"custom_logo":True},root)
            self.assertTrue(result[2][192].startswith(b"\x89PNG"))
            logo.unlink()
            logo.symlink_to(Path(root)/"other.png")
            with self.assertRaises(ValueError): prepare_brand({"custom_logo":True},root)

    async def test_switch_enforces_admin_and_aggregate_sensors(self):
        import sys
        import importlib
        from types import ModuleType
        mods={n:ModuleType(n) for n in ("homeassistant","homeassistant.components",
              "homeassistant.components.switch","homeassistant.exceptions","homeassistant.components.sensor",
              "homeassistant.helpers","homeassistant.helpers.event")}
        mods["homeassistant.components.switch"].SwitchEntity=object
        mods["homeassistant.exceptions"].Unauthorized=PermissionError
        mods["homeassistant.components.sensor"].SensorEntity=object
        mods["homeassistant.components.sensor"].SensorDeviceClass=NS(TIMESTAMP="timestamp")
        mods["homeassistant.components.sensor"].SensorStateClass=NS(TOTAL_INCREASING="total_increasing")
        mods["homeassistant.helpers.event"].async_track_time_interval=Mock()
        self.rt.entry.entry_id="demo"
        self.rt.data.update({"guests":[],"failed_count":4,"last_used":1700000000})
        self.rt.set_enabled=AsyncMock()
        with patch.dict(sys.modules,mods):
            switch=importlib.import_module("custom_components.digital_pinpad.switch").AccessSwitch(self.rt)
            sensor=importlib.import_module("custom_components.digital_pinpad.sensor").PinpadSensor
            switch.hass=self.hass
            switch._context=NS(user_id="guest")
            self.hass.auth.async_get_user.return_value.is_admin=False
            with self.assertRaises(PermissionError): await switch.async_turn_on()
            switch._context=None
            with self.assertRaises(PermissionError): await switch.async_turn_on()
            switch._context=NS(user_id=None,parent_id="trigger")
            with self.assertRaises(PermissionError): await switch.async_turn_on()
            self.rt.set_enabled.assert_not_awaited()
            self.rt.entry.data["automation_switch"]=True
            await switch.async_turn_on()
            self.rt.set_enabled.assert_awaited_once_with(True)
            self.rt.set_enabled.reset_mock()
            self.hass.auth.async_get_user.return_value.is_admin=True
            switch._context=NS(user_id="admin")
            await switch.async_turn_off()
            self.rt.set_enabled.assert_awaited_once_with(False)
            self.assertEqual(sensor(self.rt,"active_pins","Active").native_value,0)
            self.assertEqual(sensor(self.rt,"failed_count","Failed").native_value,4)
            self.assertEqual(sensor(self.rt,"last_used","Last").native_value.timestamp(),1700000000)
