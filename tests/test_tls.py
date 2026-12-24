"""Test real HTTPS transport with an ephemeral, explicitly trusted test CA/cert."""
import ipaddress
import pathlib
import shutil
import ssl
import subprocess
import tempfile
import unittest
from aiohttp import web, ClientSession, TCPConnector
from custom_components.digital_pinpad.security import NetworkSettings
from custom_components.digital_pinpad.qr import render_qr_png
from custom_components.digital_pinpad.webserver import create_app

@unittest.skipUnless(shutil.which("openssl"), "openssl needed for ephemeral test certificate")
class TLSTest(unittest.IsolatedAsyncioTestCase):
    async def test_real_https_request(self):
        with tempfile.TemporaryDirectory() as tmp:
            key, cert = pathlib.Path(tmp)/"key.pem", pathlib.Path(tmp)/"cert.pem"
            subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
                            "-subj", "/CN=127.0.0.1", "-addext", "subjectAltName=IP:127.0.0.1",
                            "-keyout", str(key), "-out", str(cert)], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            tls.load_cert_chain(cert, key)
            client_tls = ssl.create_default_context(cafile=str(cert))
            host = "127.0.0.1:8787"
            origin = f"https://{host}"
            settings = NetworkSettings("127.0.0.1", 8787,
                ipaddress.ip_network("127.0.0.0/8"), origin, host)
            calls = []
            async def authorize(pin, peer, host):
                calls.append(pin)
                return {"token":"A"*43,"expires_in":60,"openers":[{"id":"lock.front","name":"Door"}]}
            async def unlock(token, opener, peer, host):
                return {"ok":True,"openers":[]}
            async def ring():
                return True
            runner = web.AppRunner(create_app(settings, {"index.html":"keypad","style.css":"","app.js":""},authorize,unlock,ring,
                                              qr_png=render_qr_png(origin)))
            await runner.setup()
            site = web.TCPSite(runner,"127.0.0.1",0,ssl_context=tls)
            await site.start()
            port = runner.addresses[0][1]
            try:
                async with ClientSession(connector=TCPConnector(ssl=client_tls)) as session:
                    response = await session.post(f"https://127.0.0.1:{port}/api/check",
                        json={"pin":"01234567"}, headers={"Host":host, "Origin":origin})
                    self.assertEqual(response.status, 200)
                    self.assertTrue((await response.json())["ok"])
                    self.assertEqual(calls, ["01234567"])
            finally:
                await runner.cleanup()

    async def test_rotation_keeps_last_good_certificate(self):
        import asyncio
        import sys
        from types import ModuleType, SimpleNamespace
        from unittest.mock import Mock, patch
        from custom_components.digital_pinpad.certificates import Certificates, load_pair
        from cryptography import x509
        from cryptography.hazmat.primitives import serialization
        with tempfile.TemporaryDirectory() as tmp:
            key,cert=pathlib.Path(tmp)/"key.pem",pathlib.Path(tmp)/"cert.pem"
            def issue(host):
                subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","30",
                    "-subj","/CN="+host,"-addext","subjectAltName=DNS:"+host,
                    "-keyout",str(key),"-out",str(cert)], check=True,
                    stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                return x509.load_pem_x509_certificate(cert.read_bytes()).public_bytes(serialization.Encoding.DER)
            first=await asyncio.to_thread(issue,"door.example.test")
            pair=Certificates({"certificate":str(cert),"private_key":str(key)},"door.example.test")
            with self.assertRaises(ValueError):
                load_pair(cert,key,"other.example.test")
            async def accept(reader,writer):
                writer.close()
            server=await asyncio.start_server(accept,"127.0.0.1",0,ssl=pair.initial)
            port=server.sockets[0].getsockname()[1]
            ctx=ssl.create_default_context(cafile=str(cert))
            async def presented():
                reader,writer=await asyncio.open_connection("127.0.0.1",port,ssl=ctx,server_hostname="door.example.test")
                der=writer.get_extra_info("ssl_object").getpeercert(binary_form=True)
                writer.close()
                await writer.wait_closed()
                return der
            ha=SimpleNamespace(config=SimpleNamespace(language="en"),async_add_executor_job=asyncio.to_thread)
            mod=ModuleType("homeassistant.components")
            mod.persistent_notification=Mock()
            with patch.dict(sys.modules,{"homeassistant.components":mod}):
                async with server:
                    self.assertEqual(await presented(),first)
                    key.write_text("invalid")
                    await pair.check(ha)
                    self.assertTrue(pair.error)
                    self.assertEqual(await presented(),first)
                    await asyncio.to_thread(issue,"other.example.test")
                    await pair.check(ha)
                    self.assertTrue(pair.error)
                    self.assertEqual(await presented(),first)
                    second=await asyncio.to_thread(issue,"door.example.test")
                    ctx=ssl.create_default_context(cafile=str(cert))
                    await pair.check(ha)
                    self.assertFalse(pair.error)
                    self.assertNotEqual(first,second)
                    self.assertEqual(await presented(),second)
