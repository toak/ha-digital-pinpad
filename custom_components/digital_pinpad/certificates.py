"""Prepare and atomically select renewed TLS contexts for new connections."""
from datetime import datetime, timezone
from pathlib import Path
import ipaddress
import ssl
from cryptography import x509


def matches(cert, host):
    try:
        names = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    except x509.ExtensionNotFound:
        return False
    try:
        return ipaddress.ip_address(host) in names.get_values_for_type(x509.IPAddress)
    except ValueError:
        host = host.lower()
        return any(name.lower() == host or (name.startswith("*.") and
                   host.count(".") == name.count(".") and host.endswith(name[1:].lower()))
                   for name in names.get_values_for_type(x509.DNSName))


def load_pair(cert_path, key_path, host):
    pem = Path(cert_path).read_bytes()
    cert = x509.load_pem_x509_certificate(pem)
    now = datetime.now(timezone.utc)
    if not (cert.not_valid_before_utc <= now < cert.not_valid_after_utc and matches(cert, host)):
        raise ValueError("Certificate does not cover the configured host or date")
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(cert_path, key_path, password=lambda: b"")
    if Path(cert_path).read_bytes() != pem:
        raise ValueError("Certificate changed during reload")
    return context, cert.not_valid_after_utc, pem


class Certificates:
    def __init__(self, cfg, host):
        self.args = (cfg["certificate"], cfg["private_key"], host)
        self.initial, self.expires, self.pem = load_pair(*self.args)
        self.current = self.initial
        self.error = False
        self.initial.sni_callback = self.select

    def select(self, sock, server_name, context):
        sock.context = self.current

    async def check(self, hass):
        try:
            current, expires, pem = await hass.async_add_executor_job(load_pair, *self.args)
            if pem != self.pem:
                self.current, self.expires, self.pem = current, expires, pem
            self.error = False
        except Exception:
            self.error = True
        from homeassistant.components import persistent_notification
        notification_id = "digital_pinpad_tls"
        if self.error or (self.expires - datetime.now(timezone.utc)).days < 14:
            de = hass.config.language.startswith("de")
            msg = ("Zertifikat und Schlüssel prüfen. Aktives Zertifikat gültig bis " if de else
                   "Check certificate and key. Active certificate expires on ")
            persistent_notification.async_create(hass, msg+self.expires.isoformat(), title="Digital PIN Pad · TLS", notification_id=notification_id)
        else:
            persistent_notification.async_dismiss(hass, notification_id)
