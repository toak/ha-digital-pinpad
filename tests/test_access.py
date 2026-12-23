"""Schedules, state feedback, and durable abuse limits."""
from datetime import datetime
import json
from types import SimpleNamespace
import unittest
from zoneinfo import ZoneInfo
from custom_components.digital_pinpad.access import validate_schedule, within_schedule
from custom_components.digital_pinpad.abuse import is_blocked, peer_key, record_failure
from custom_components.digital_pinpad.states import normalize_state


class AccessTests(unittest.TestCase):
    def allowed(self, schedule, date):
        now = datetime.fromisoformat(date).replace(tzinfo=ZoneInfo("Europe/Vienna")).timestamp()
        return within_schedule({"schedule": schedule}, now, "Europe/Vienna")

    def test_schedule_boundaries_and_overnight(self):
        day = {"days": [0], "start": "08:00", "end": "17:00"}
        self.assertFalse(self.allowed(day, "2026-12-21T07:59"))
        self.assertTrue(self.allowed(day, "2026-12-21T08:00"))
        self.assertFalse(self.allowed(day, "2026-12-21T17:00"))
        self.assertFalse(self.allowed(day, "2026-12-22T09:00"))
        night = {"days": [0], "start": "22:00", "end": "06:00"}
        self.assertTrue(self.allowed(night, "2026-12-21T22:00"))
        self.assertTrue(self.allowed(night, "2026-12-22T05:59"))
        self.assertFalse(self.allowed(night, "2026-12-22T06:00"))
        self.assertFalse(self.allowed(night, "2026-12-22T23:00"))
        self.assertTrue(self.allowed({"days":[0],"start":"00:00","end":"00:00"}, "2026-12-21T23:59"))

    def test_invalid_and_paused_fail_closed(self):
        for schedule in ({}, {"days": [],"start":"00:00","end":"00:00"},
                         {"days":[True],"start":"00:00","end":"00:00"},
                         {"days":[0],"start":"24:00","end":"00:00"}):
            with self.assertRaises(ValueError):
                validate_schedule(schedule)
            self.assertFalse(within_schedule({"schedule":schedule}, 10000, "UTC"))
        self.assertFalse(within_schedule({"paused": True}, 10000, "UTC"))
        self.assertTrue(within_schedule({}, 10000, "UTC"))

    def test_abuse_persisted_and_expiring(self):
        peer = peer_key("aa"*32, "192.168.1.1")
        data = {}
        for i in range(3):
            self.assertFalse(is_blocked(data, peer, 10000+i))
            self.assertEqual(record_failure(data, peer, 10000+i), i==2)
        data = json.loads(json.dumps(data))
        self.assertNotIn("192.168.1.1", repr(data))
        self.assertTrue(is_blocked(data, peer, 10003))
        self.assertFalse(is_blocked(data, peer, 10063))
        for i in range(15):
            other = peer_key("aa"*32, str(i))
            record_failure(data, other, 10064+i)
        self.assertTrue(is_blocked(data, "unrelated", 10080))
        self.assertFalse(is_blocked(data, "unrelated", 10400))
        for i in range(12):
            record_failure(data, str(i), 10400+i)
        self.assertTrue(is_blocked(data, "unrelated", 10413))
        self.assertFalse(is_blocked(data, "unrelated", 14000))

    def test_state_normalization(self):
        for domain,raw,expected in [("cover","opening","opening"),("cover","closed","closed"),
                                    ("lock","unlocked","unlocked"),("binary_sensor","on","open"),
                                    ("binary_sensor","off","closed"),("cover","unavailable","unavailable"),
                                    ("cover","invalid","unknown")]:
            self.assertEqual(normalize_state(domain+".x", SimpleNamespace(state=raw)), expected)
