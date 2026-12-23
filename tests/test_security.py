import time
import unittest
from cryptography.fernet import Fernet
from custom_components.digital_pinpad.security import (
    allocate_pin, consume_use, detect_local_network, DuplicatePinError, grant_limits, encrypt_display_pin, decrypt_display_pin,
    InvalidPinError, parse_network, valid_new_pin, valid_pin, valid_wifi_ssid, random_pin, digest_pin,
    eligible, match_pin, Limiter
)

def adapter(address, prefix, *, enabled=True, default=False):
    return {"enabled": enabled, "default": default,
            "ipv4": [{"address": address, "network_prefix": prefix}]}

class NetworkDetectionTests(unittest.TestCase):
    def test_home_network(self):
        detected = detect_local_network([adapter("192.168.78.20", 24, default=True)])
        self.assertEqual(detected, ("192.168.78.20", "192.168.78.0/24"))
        network = parse_network(detected[0], 8787, detected[1], "https://door.example.net:8787")
        self.assertTrue(network.allows("192.168.78.90"))
        self.assertFalse(network.allows("192.168.79.1"))
        self.assertFalse(network.allows("8.8.8.8"))

    def test_real_prefix_not_assumed(self):
        self.assertEqual(detect_local_network([adapter("192.168.79.20", 23)]),
                         ("192.168.79.20", "192.168.78.0/23"))
        self.assertEqual(detect_local_network([adapter("10.2.3.45", 26)]),
                         ("10.2.3.45", "10.2.3.0/26"))

    def test_prefer_enabled_default(self):
        self.assertEqual(detect_local_network([
            adapter("172.18.0.2", 16),
            adapter("192.168.1.9", 24, default=True),
            adapter("10.0.0.1", 24, enabled=False, default=True),
        ]), ("192.168.1.9", "192.168.1.0/24"))

    def test_ambiguous_network_requires_manual_input(self):
        for default in (False, True):
            self.assertIsNone(detect_local_network([
                adapter("192.168.1.9", 24, default=default),
                adapter("10.0.0.1", 24, default=default),
            ]))

    def test_no_suitable_adapter(self):
        for item in [adapter("192.168.1.9", 24, enabled=False),
                     adapter("8.8.8.8", 24, default=True),
                     adapter("169.254.1.2", 16), adapter("127.0.0.1", 8),
                     adapter("10.0.0.1", 0), adapter("10.0.0.1", 32),
                     adapter("192.168.1.1", 33), adapter("not an IP", 24),
                     {"enabled": True, "ipv4": [{}]}]:
            with self.subTest(item=item):
                self.assertIsNone(detect_local_network([item]))
        self.assertIsNone(detect_local_network([]))

    def test_manual_override_for_guest_vlan(self):
        detected = detect_local_network([adapter("192.168.78.20", 24)])
        network = parse_network(detected[0], 8787, "192.168.30.0/24", "https://door.example.net:8787")
        self.assertTrue(network.allows("192.168.30.5"))
        self.assertFalse(network.allows("192.168.78.10"))

class SecurityTests(unittest.TestCase):
    def test_guest_network(self):
        net = parse_network("192.168.10.20", 8787, "192.168.30.0/24",
                            "https://door.example.net:8787/")
        self.assertTrue(net.allows("192.168.30.99"))
        self.assertFalse(net.allows("192.168.10.1"))
        self.assertFalse(net.allows("8.8.8.8"))
        self.assertFalse(net.allows("::1"))
        self.assertEqual(net.origin, "https://door.example.net:8787")

    def test_bad_network_settings(self):
        for args in [
            ("127.0.0.1", 8787, "192.168.30.0/24", "https://door.example.net:8787"),
            ("8.8.8.8", 8787, "", "https://door.example.net:8787"),
            ("::", 8787, "", "https://door.example.net:8787"),
            ("192.168.10.20", 8787, "0.0.0.0/0", "https://door.example.net:8787"),
            ("192.168.10.20", 8787, "192.168.30.0/24", "http://door.example.net:8787"),
            ("192.168.10.20", 8787, "192.168.30.0/24", "https://door.example.net:9999"),
            ("192.168.10.20", 8123, "192.168.30.0/24", "https://door.example.net:8123"),
            ("192.168.10.20", 8787, "192.168.30.0/24", "https://u:p@door.example.net:8787"),
        ]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                parse_network(*args)

    def test_default_listen_all_private_clients(self):
        for bind in (None, "", "0.0.0.0"):
            for subnet in (None, ""):
                settings = parse_network(bind, 8787, subnet, "https://door.example.net:8787")
                self.assertEqual(settings.bind, "0.0.0.0")
                self.assertIsNone(settings.network)
                for peer in ("192.168.178.21", "192.168.30.15", "10.4.0.1", "172.16.0.1", "172.31.255.254"):
                    with self.subTest(peer=peer):
                        self.assertTrue(settings.allows(peer))
                for peer in ("8.8.8.8", "172.32.0.1", "100.64.0.1", "127.0.0.1", "169.254.1.1", "::1", "::ffff:192.168.1.1", "invalid"):
                    with self.subTest(peer=peer):
                        self.assertFalse(settings.allows(peer))

    def test_wildcard_listen_with_explicit_subnet(self):
        settings = parse_network("0.0.0.0", 8787, "192.168.178.0/24", "https://door.example.net:8787")
        self.assertEqual(settings.bind, "0.0.0.0")
        self.assertTrue(settings.allows("192.168.178.42"))
        self.assertFalse(settings.allows("192.168.30.42"))
        self.assertFalse(settings.allows("8.8.8.8"))

    def test_specific_bind_with_default_private_clients(self):
        settings = parse_network("192.168.178.21", 8787, "", "https://door.example.net:8787")
        self.assertEqual(settings.bind, "192.168.178.21")
        self.assertTrue(settings.allows("10.1.2.3"))
        self.assertFalse(settings.allows("8.8.8.8"))

    def test_optional_wifi_name(self):
        for value in ("", "Home WiFi", "WLAN & Gäste", "x"*32, "ä"*16, 'Guest <WiFi>'):
            with self.subTest(value=value):
                self.assertTrue(valid_wifi_ssid(value))
        for value in (None, 42, "a"*33, "ä"*17, "Guest\nWiFi", "Guest\x00WiFi"):
            with self.subTest(value=value):
                self.assertFalse(valid_wifi_ssid(value))

    def test_pin_validity_and_hash(self):
        pin = random_pin()
        self.assertEqual(len(pin), 6)
        self.assertTrue(valid_new_pin(pin))
        self.assertTrue(valid_new_pin("012345"))
        self.assertFalse(valid_new_pin("01234567"))
        self.assertTrue(valid_pin("01234567"))
        self.assertTrue(valid_pin(pin))
        self.assertFalse(valid_pin(12345678))
        self.assertFalse(valid_pin("1234567"))
        self.assertFalse(valid_pin("１２３４５６７８"))
        a = digest_pin("01234567", "aa"*32)
        b = digest_pin("01234568", "aa"*32)
        self.assertNotEqual(a,b)
        self.assertNotEqual(a, digest_pin("01234567", "bb"*32))
        self.assertEqual(a, digest_pin("01234567", "aa"*32))
        guest = {"digest": a, "expires": time.time()+60, "remaining": 1}
        self.assertIs(match_pin(a, [guest]), guest)
        self.assertIsNone(match_pin(b, [guest]))
        self.assertTrue(eligible(guest, time.time()))
        guest["remaining"] = 0
        self.assertFalse(eligible(guest, time.time()))
        guest["remaining"] = 1
        self.assertFalse(eligible(guest, time.time()+61))

    def test_custom_pin_and_duplicate(self):
        salt = "aa" * 32
        pin, hashed = allocate_pin("012345", salt, [])
        self.assertEqual(pin, "012345")
        self.assertEqual(hashed, digest_pin(pin, salt))
        self.assertNotEqual(pin, hashed)
        with self.assertRaises(DuplicatePinError):
            allocate_pin(pin, salt, [{"digest": hashed}])
        for value in ("123", "01234567", "１２３４５６", "abcdef"):
            with self.assertRaises(InvalidPinError):
                allocate_pin(value, salt, [])
        generated, digest = allocate_pin("", salt, [{"digest": hashed}])
        self.assertTrue(valid_new_pin(generated))
        self.assertNotEqual(digest, hashed)

    def test_permanent_and_finite_grants(self):
        now = 1000
        expiry, uses = grant_limits(0, 0, now)
        self.assertIsNone(expiry)
        self.assertIsNone(uses)
        guest = {"expires": expiry, "remaining": uses}
        self.assertTrue(eligible(guest, 10**12))
        consume_use(guest)
        self.assertIsNone(guest["remaining"])
        expiry, uses = grant_limits(1, 0, now)
        self.assertEqual(expiry, now + 86400)
        self.assertTrue(eligible({"expires": expiry, "remaining": uses}, now+86399))
        self.assertFalse(eligible({"expires": expiry, "remaining": uses}, now+86400))
        self.assertEqual(grant_limits(30, 20, now), (now + 30*86400, 20))
        # Stored legacy timestamps remain absolute seconds, not durations.
        self.assertFalse(eligible({"expires": now+3600, "remaining": None}, now+3600))
        expiry, uses = grant_limits(0, 1, now)
        guest = {"expires": expiry, "remaining": uses}
        self.assertTrue(eligible(guest, 10**12))
        consume_use(guest)
        self.assertFalse(eligible(guest, 10**12))
        for days, uses in ((-1, 0), (0, -1), (31, 0), (0, 501), (1.5, 0), (True, 0)):
            with self.assertRaises(ValueError):
                grant_limits(days, uses, now)

    def test_recoverable_pin(self):
        key = Fernet.generate_key().decode("ascii")
        token = encrypt_display_pin("012345", key)
        guest = {"display_pin": token, "digest": "legacy_hash"}
        self.assertNotEqual(token, "012345")
        self.assertEqual(decrypt_display_pin(guest, key), "012345")
        self.assertIsNone(decrypt_display_pin(guest, Fernet.generate_key().decode("ascii")))
        self.assertIsNone(decrypt_display_pin({"digest": "legacy_hash"}, key))
        self.assertIsNone(decrypt_display_pin({"display_pin": "invalid"}, key))

    def test_explicit_aliases_only(self):
        settings = parse_network(None, 8787, None, "https://door.example.net:8787", "homeassistant, HOMEASSISTANT.fritz.box\n192.168.178.21")
        self.assertEqual(settings.allowed_hosts, {"door.example.net:8787", "homeassistant:8787", "homeassistant.fritz.box:8787", "192.168.178.21:8787"})
        self.assertEqual(settings.origin, "https://door.example.net:8787")
        for alias in ("*.example.net", "https://example.net", "homeassistant:8123", "homeassistant/path", "evil..test"):
            with self.assertRaises(ValueError):
                parse_network(None, 8787, None, "https://door.example.net:8787", alias)

    def test_rate_limit(self):
        now = [0]
        limiter = Limiter(2, 3, 10, lambda: now[0])
        self.assertTrue(limiter.allow("a"))
        self.assertTrue(limiter.allow("a"))
        self.assertFalse(limiter.allow("a"))
        self.assertTrue(limiter.allow("b"))
        self.assertFalse(limiter.allow("c"))
        now[0] = 10
        self.assertTrue(limiter.allow("a"))

if __name__ == "__main__":
    unittest.main()
