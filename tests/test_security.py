import time
import unittest
from custom_components.digital_pinpad.security import (
    parse_network, valid_pin, random_pin, digest_pin, eligible, match_pin, Limiter
)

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
