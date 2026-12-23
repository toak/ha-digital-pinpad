import time
import unittest
from custom_components.digital_pinpad.security import (
    detect_local_network, parse_network, valid_pin, random_pin, digest_pin, eligible, match_pin, Limiter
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
            ("0.0.0.0", 8787, "192.168.30.0/24", "https://door.example.net:8787"),
            ("192.168.10.20", 8787, "0.0.0.0/0", "https://door.example.net:8787"),
            ("192.168.10.20", 8787, "192.168.30.0/24", "http://door.example.net:8787"),
            ("192.168.10.20", 8787, "192.168.30.0/24", "https://door.example.net:9999"),
            ("192.168.10.20", 8123, "192.168.30.0/24", "https://door.example.net:8123"),
            ("192.168.10.20", 8787, "192.168.30.0/24", "https://u:p@door.example.net:8787"),
        ]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                parse_network(*args)

    def test_pin_validity_and_hash(self):
        pin = random_pin()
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
