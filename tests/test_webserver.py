import ipaddress
import unittest
from pathlib import Path
from aiohttp.test_utils import TestClient, TestServer
from custom_components.digital_pinpad.security import NetworkSettings, parse_network
from custom_components.digital_pinpad.qr import render_qr_png
from custom_components.digital_pinpad.webserver import create_app

class WebTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.open_calls = []
        self.selected = []
        self.bell_calls = 0
        self.status_calls = []
        self.origin = "https://door.example.net:8787"
        self.host = "door.example.net:8787"
        self.net = NetworkSettings("127.0.0.1", 8787, ipaddress.ip_network("127.0.0.0/8"), self.origin, self.host)
        self.assets = {"index.html":"keypad", "style.css":"", "app.js":""}
        self.client = await self.make_client(self.net)

    async def make_client(self, net, tls=False, wifi_ssid=""):
        async def authorize(pin, peer, host):
            self.open_calls.append(pin)
            if pin in ("012345", "01234567"):
                return {"token":"A"*43,"expires_in":60,"openers":[{"id":"lock.front","name":"Haustüre"}]}
            return None
        async def unlock(token, opener, peer, host):
            self.selected.append((token,opener))
            return {"ok":True,"openers":[]} if token=="A"*43 and opener=="lock.front" else None
        async def status(token, peer, host):
            self.status_calls.append((token, peer, host))
            return [{"id":"cover.garage","name":"Garage","state":"opening","can_open":False}] if token=="A"*43 else None
        async def ring():
            self.bell_calls += 1
            return True
        c = TestClient(TestServer(create_app(net, self.assets, authorize, unlock, ring,
                                            qr_png=render_qr_png(net.origin), wifi_ssid=wifi_ssid, require_tls=tls, status=status)))
        await c.start_server()
        self.addAsyncCleanup(c.close)
        return c

    def headers(self, **kwargs):
        return {"Host": self.host, "Origin": self.origin} | kwargs

    async def test_valid_open(self):
        response = await self.client.post("/api/check", json={"pin":"01234567"}, headers=self.headers())
        self.assertEqual(response.status, 200)
        self.assertTrue((await response.json())["ok"])
        self.assertEqual(self.open_calls, ["01234567"])
        self.assertEqual(response.headers["Cache-Control"], "no-store")

    async def test_six_digit_open(self):
        response = await self.client.post("/api/check", json={"pin":"012345"}, headers=self.headers())
        self.assertEqual(response.status, 200)
        self.assertEqual(self.open_calls, ["012345"])

    async def test_wrong_and_malformed_pin(self):
        for body in [{"pin":"11111111"}, {"pin":"123"}, {"pin":"01234567", "entity":"lock.test"}]:
            response = await self.client.post("/api/check", json=body, headers=self.headers())
            self.assertEqual(response.status, 403)
        self.assertEqual(self.open_calls, ["11111111"])

    async def test_wrong_origin_and_host(self):
        for headers in [self.headers(Origin="https://attacker.invalid"), {"Host":self.host}, self.headers(Host="other.invalid")]:
            response = await self.client.post("/api/check", json={"pin":"01234567"}, headers=headers)
            self.assertEqual(response.status, 403)
        self.assertEqual(self.open_calls, [])

    async def test_alternate_host_and_same_origin_only(self):
        net = NetworkSettings("127.0.0.1", 8787, ipaddress.ip_network("127.0.0.0/8"), self.origin, self.host,
                              frozenset({"homeassistant:8787"}))
        c = await self.make_client(net)
        alias_headers = {"Host": "homeassistant:8787", "Origin": "https://homeassistant:8787"}
        self.assertEqual((await c.get("/", headers=alias_headers)).status, 200)
        bad = alias_headers | {"Origin": self.origin}
        self.assertEqual((await c.post("/api/check", json={"pin":"012345"}, headers=bad)).status, 403)
        bad = alias_headers | {"Host": "unknown:8787"}
        self.assertEqual((await c.post("/api/check", json={"pin":"012345"}, headers=bad)).status, 403)
        self.assertEqual(self.open_calls, [])
        self.assertEqual((await c.post("/api/check", json={"pin":"012345"}, headers=alias_headers)).status, 200)
        self.assertEqual(self.open_calls, ["012345"])

    async def test_no_forwarded_ip_bypass(self):
        different_net = NetworkSettings("127.0.0.1", 8787, ipaddress.ip_network("192.168.30.0/24"), self.origin, self.host)
        c = await self.make_client(different_net)
        response = await c.get("/", headers=self.headers(**{"X-Forwarded-For":"192.168.30.15"}))
        self.assertEqual(response.status, 403)

    async def test_default_filter_applies_to_all_routes(self):
        # TestServer connects from loopback, which is not an allowed private
        # LAN source. Spoofed forwarded headers must not permit any action.
        c = await self.make_client(parse_network(None, 8787, None, self.origin))
        headers = self.headers(**{"X-Forwarded-For": "192.168.178.10"})
        for path in ("/", "/app.js", "/style.css", "/qr", "/qr.png"):
            response = await c.get(path, headers=headers)
            self.assertEqual(response.status, 403)
        for path, body in (("/api/check", {"pin": "01234567"}), ("/api/open", {"token":"A"*43, "opener":"lock.front"}), ("/api/ring", {})):
            response = await c.post(path, headers=headers, json=body)
            self.assertEqual(response.status, 403)
        self.assertEqual(self.open_calls, [])
        self.assertEqual(self.bell_calls, 0)

    async def test_tls_required(self):
        c = await self.make_client(self.net, tls=True)
        response = await c.get("/", headers=self.headers(**{"X-Forwarded-Proto":"https"}))
        self.assertEqual(response.status, 403)

    async def test_separate_bell_and_pin_rate_limit(self):
        for _ in range(6):
            resp = await self.client.post("/api/check", json={"pin":"11111111"}, headers=self.headers())
            self.assertEqual(resp.status, 403)
        resp = await self.client.post("/api/check", json={"pin":"01234567"}, headers=self.headers())
        self.assertEqual(resp.status, 429)
        # The rejected request never reaches PIN verification or its alert hook.
        self.assertEqual(self.open_calls, ["11111111"] * 6)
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

    async def test_guest_server_does_not_expose_admin_panel_or_api(self):
        for path in ("/digital-pinpad", "/panel.js", "/api/digital_pinpad/panel.js", "/api/websocket"):
            response = await self.client.get(path, headers=self.headers())
            self.assertEqual(response.status, 404)
        response = await self.client.post("/api/digital_pinpad/admin", json={"action": "get"}, headers=self.headers())
        self.assertEqual(response.status, 404)

    async def test_qr_printout_with_optional_wifi_name(self):
        response = await self.client.get("/qr", headers=self.headers())
        html = await response.text()
        self.assertIn("<h1>Digitales Pinpad</h1>", html)
        self.assertIn('class="qr-sign"', html)
        self.assertIn("Mit dem WLAN verbinden und QR-Code scannen.", html)
        self.assertNotIn('class="wifi-name"', html)
        c = await self.make_client(self.net, wifi_ssid='Gäste & <WLAN>')
        response = await c.get("/qr", headers=self.headers())
        html = await response.text()
        self.assertIn('Mit dem WLAN <strong class="wifi-name">"Gäste &amp; &lt;WLAN&gt;"</strong> verbinden und QR-Code scannen.', html)
        self.assertNotIn("<WLAN>", html)
        self.assertEqual(await (await c.get("/qr.png", headers=self.headers())).read(), render_qr_png(self.origin))

    def test_print_style_has_cutout_frame(self):
        css = (Path(__file__).parent.parent / "custom_components/digital_pinpad/web/style.css").read_text()
        print_css = css.split("@media print", 1)[1]
        self.assertIn("width: 80mm", print_css)
        self.assertIn("border: .6mm solid black", print_css)
        self.assertIn("border-radius: 3mm", print_css)
        self.assertIn("break-inside: avoid", print_css)
        self.assertIn(".qr-page nav { display: none }", print_css)

    async def test_qr_page_and_image_read_only(self):
        response = await self.client.get("/qr", headers=self.headers())
        self.assertEqual(response.status, 200)
        self.assertIn(self.origin, await response.text())
        response = await self.client.get("/qr.png", headers=self.headers())
        self.assertEqual(response.content_type, "image/png")
        self.assertEqual(await response.read(), render_qr_png(self.origin))
        self.assertIn("img-src 'self'", response.headers["Content-Security-Policy"])
        response = await self.client.get("/qr.png", headers=self.headers(Host="unknown:8787"))
        self.assertEqual(response.status, 403)
        self.assertEqual(self.open_calls, [])
        self.assertEqual(self.bell_calls, 0)

    async def test_check_does_not_dispatch_and_open_requires_token(self):
        r=await self.client.post("/api/check",json={"pin":"012345"},headers=self.headers())
        data=await r.json()
        self.assertTrue(data["ok"])
        self.assertEqual(self.selected,[])
        for payload in ({"pin":"012345"},{"token":"short","opener":"lock.front"},{"token":data["token"],"opener":"button.bell","service":"press"}):
            r=await self.client.post("/api/open",json=payload,headers=self.headers())
            self.assertEqual(r.status,403)
        self.assertEqual(self.selected,[])
        r=await self.client.post("/api/open",json={"token":data["token"],"opener":"lock.front"},headers=self.headers())
        self.assertEqual(r.status,200)
        self.assertEqual(self.selected,[(data["token"],"lock.front")])
        self.assertEqual(r.headers["Cache-Control"],"no-store")

    async def test_status_is_token_bound_and_read_only(self):
        for headers in (self.headers(Origin="https://attacker.invalid"), self.headers(Host="other.invalid")):
            response=await self.client.post("/api/status",json={"token":"A"*43},headers=headers)
            self.assertEqual(response.status,403)
        self.assertEqual(self.status_calls,[])
        result=await self.client.post("/api/status",json={"token":"B"*43},headers=self.headers())
        self.assertEqual(result.status,403)
        result=await self.client.post("/api/status",json={"token":"A"*43},headers=self.headers())
        self.assertEqual(result.status,200)
        self.assertEqual((await result.json())["openers"][0]["state"],"opening")
        self.assertEqual(self.selected,[])
        self.assertEqual(self.open_calls,[])

    async def test_installable_guest_assets_and_no_secret_cache(self):
        from custom_components.digital_pinpad.branding import prepare_brand
        from custom_components.digital_pinpad import webserver
        base=Path(webserver.__file__).parent/"web"
        assets={name:(base/name).read_text() for name in ("app.js","index.html","style.css","sw.js")}
        async def unused(*args):
            raise AssertionError("Asset requests must not invoke actions")
        c=TestClient(TestServer(create_app(self.net,assets,unused,unused,unused,qr_png=b"",
            brand=prepare_brand({"guest_title":"Test <Home>"},"."),require_tls=False)))
        await c.start_server()
        self.addAsyncCleanup(c.close)
        for path in ("/","/sw.js","/manifest.webmanifest","/icon-192.png","/icon-512.png"):
            r=await c.get(path,headers=self.headers())
            self.assertEqual(r.status,200)
            self.assertEqual(r.headers["Cache-Control"],"no-store")
            if path=="/":
                self.assertIn("Test &lt;Home&gt;",await r.text())
            if path=="/sw.js":
                self.assertNotIn("caches.",await r.text())
            if path=="/manifest.webmanifest":
                self.assertEqual((await r.json(content_type=None))["start_url"],"/")
            self.assertEqual((await c.get(path,headers=self.headers(Host="other.invalid"))).status,403)
