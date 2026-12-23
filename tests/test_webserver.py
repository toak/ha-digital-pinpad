import ipaddress
import unittest
from aiohttp.test_utils import TestClient, TestServer
from custom_components.digital_pinpad.security import NetworkSettings
from custom_components.digital_pinpad.webserver import create_app

class WebTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.open_calls = []
        self.bell_calls = 0
        self.origin = "https://door.example.net:8787"
        self.host = "door.example.net:8787"
        self.net = NetworkSettings("127.0.0.1", 8787, ipaddress.ip_network("127.0.0.0/8"), self.origin, self.host)
        self.assets = {"index.html":"keypad", "style.css":"", "app.js":""}
        self.client = await self.make_client(self.net)

    async def make_client(self, net, tls=False):
        async def unlock(pin):
            self.open_calls.append(pin)
            return pin == "01234567"
        async def ring():
            self.bell_calls += 1
            return True
        c = TestClient(TestServer(create_app(net, self.assets, unlock, ring, require_tls=tls)))
        await c.start_server()
        self.addAsyncCleanup(c.close)
        return c

    def headers(self, **kwargs):
        return {"Host": self.host, "Origin": self.origin} | kwargs

    async def test_valid_open(self):
        response = await self.client.post("/api/open", json={"pin":"01234567"}, headers=self.headers())
        self.assertEqual(response.status, 200)
        self.assertTrue((await response.json())["ok"])
        self.assertEqual(self.open_calls, ["01234567"])
        self.assertEqual(response.headers["Cache-Control"], "no-store")

    async def test_wrong_and_malformed_pin(self):
        for body in [{"pin":"11111111"}, {"pin":"123"}, {"pin":"01234567", "entity":"lock.test"}]:
            response = await self.client.post("/api/open", json=body, headers=self.headers())
            self.assertEqual(response.status, 403)
        self.assertEqual(self.open_calls, ["11111111"])

    async def test_wrong_origin_and_host(self):
        for headers in [self.headers(Origin="https://attacker.invalid"), {"Host":self.host}, self.headers(Host="other.invalid")]:
            response = await self.client.post("/api/open", json={"pin":"01234567"}, headers=headers)
            self.assertEqual(response.status, 403)
        self.assertEqual(self.open_calls, [])

    async def test_no_forwarded_ip_bypass(self):
        different_net = NetworkSettings("127.0.0.1", 8787, ipaddress.ip_network("192.168.30.0/24"), self.origin, self.host)
        c = await self.make_client(different_net)
        response = await c.get("/", headers=self.headers(**{"X-Forwarded-For":"192.168.30.15"}))
        self.assertEqual(response.status, 403)

    async def test_tls_required(self):
        c = await self.make_client(self.net, tls=True)
        response = await c.get("/", headers=self.headers(**{"X-Forwarded-Proto":"https"}))
        self.assertEqual(response.status, 403)

    async def test_separate_bell_and_pin_rate_limit(self):
        for _ in range(6):
            resp = await self.client.post("/api/open", json={"pin":"11111111"}, headers=self.headers())
            self.assertEqual(resp.status, 403)
        resp = await self.client.post("/api/open", json={"pin":"01234567"}, headers=self.headers())
        self.assertEqual(resp.status, 429)
        for _ in range(2):
            resp = await self.client.post("/api/ring", json={}, headers=self.headers())
            self.assertEqual(resp.status, 200)
        resp = await self.client.post("/api/ring", json={}, headers=self.headers())
        self.assertEqual(resp.status, 429)
        self.assertEqual(self.bell_calls, 2)

    async def test_page_and_no_other_api(self):
        resp = await self.client.get("/", headers=self.headers())
        self.assertEqual(resp.status, 200)
        self.assertIn("frame-ancestors 'none'", resp.headers["Content-Security-Policy"])
        resp = await self.client.get("/api/states", headers=self.headers())
        self.assertEqual(resp.status, 404)
