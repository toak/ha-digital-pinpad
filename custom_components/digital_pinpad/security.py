"""Standalone validation, credentials and throttling."""
from __future__ import annotations

import hashlib
import hmac
import ipaddress
import re
import secrets
import time
from collections import defaultdict, deque
from dataclasses import dataclass
from urllib.parse import urlsplit

from cryptography.fernet import Fernet, InvalidToken

from .const import LEGACY_PIN_LENGTH, PIN_LENGTH, MAX_VALIDITY_DAYS

PRIVATE_NETWORKS = tuple(ipaddress.ip_network(n) for n in (
    "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"
))

def detect_local_network(adapters) -> tuple[str, str] | None:
    """Suggest a private bind address and its actual interface subnet.

    Honor HA's enabled adapters, preferring a unique default-route address.
    Ambiguous or unsuitable configurations return no suggestion.
    """
    candidates = set()
    preferred = set()
    for adapter in adapters:
        if not adapter.get("enabled"):
            continue
        for info in adapter.get("ipv4", []):
            try:
                interface = ipaddress.IPv4Interface(
                    f"{info['address']}/{info['network_prefix']}"
                )
            except (KeyError, TypeError, ValueError):
                continue
            if not any(interface.network.subnet_of(p) for p in PRIVATE_NETWORKS):
                continue
            # A host-only interface cannot serve other local Wi-Fi clients.
            if interface.network.prefixlen == 32:
                continue
            candidate = (str(interface.ip), str(interface.network))
            candidates.add(candidate)
            if adapter.get("default"):
                preferred.add(candidate)
    choices = preferred or candidates
    return next(iter(choices)) if len(choices) == 1 else None

@dataclass(frozen=True)
class NetworkSettings:
    bind: str
    port: int
    network: ipaddress.IPv4Network | None
    origin: str
    host: str
    additional_hosts: frozenset[str] = frozenset()

    @property
    def allowed_hosts(self) -> frozenset[str]:
        return self.additional_hosts | {self.host}

    def allows(self, peer: str) -> bool:
        try:
            address = ipaddress.IPv4Address(peer)
            if self.network is not None:
                return address in self.network
            # With no explicit CIDR, accept any private IPv4 source, but never
            # public, loopback, link-local, IPv6 or carrier-grade NAT addresses.
            return any(address in p for p in PRIVATE_NETWORKS)
        except (TypeError, ValueError):
            return False

def parse_network(bind: str | None, port: int, subnet: str | None, url: str,
                  additional_hosts: str | None = None) -> NetworkSettings:
    addr = ipaddress.IPv4Address(bind if bind not in (None, "") else "0.0.0.0")
    net = ipaddress.IPv4Network(subnet, strict=True) if subnet not in (None, "") else None
    if not addr.is_unspecified and not any(addr in p for p in PRIVATE_NETWORKS):
        raise ValueError("Bind to all IPv4 interfaces (0.0.0.0) or a private IPv4 address.")
    if net is not None and not any(net.subnet_of(p) for p in PRIVATE_NETWORKS):
        raise ValueError("Allowed subnet must be private IPv4.")
    if not 1024 <= port <= 65535 or port == 8123:
        raise ValueError("Use a dedicated non-privileged port.")
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username or
        parsed.password or parsed.path not in ("", "/") or parsed.query or
        parsed.fragment or parsed.port != port):
        raise ValueError("Use an HTTPS origin with the explicit matching port.")
    host = parsed.netloc.lower()
    if not re.fullmatch(r"[a-z0-9.-]+:[0-9]+", host):
        raise ValueError("Use an IPv4 address or normal DNS hostname.")
    aliases = set()
    for alias in re.split(r"[,\n]+", additional_hosts or ""):
        alias = alias.strip().lower()
        if not alias:
            continue
        if len(alias) > 253 or not all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
                                       for label in alias.split(".")):
            raise ValueError("Additional hosts must be exact DNS names or IPv4 addresses without ports.")
        aliases.add(f"{alias}:{port}")
    return NetworkSettings(str(addr), port, net, f"https://{host}", host, frozenset(aliases))

def valid_wifi_ssid(value: object) -> bool:
    """Optional printable Wi-Fi name, limited to 32 UTF-8 bytes."""
    if not isinstance(value, str):
        return False
    if not value:
        return True
    try:
        return value.isprintable() and len(value.encode("utf-8")) <= 32
    except UnicodeError:
        return False


def valid_pin(value: object) -> bool:
    """Accept current PINs and existing eight-digit grants for compatibility."""
    return isinstance(value, str) and re.fullmatch(
        rf"(?:[0-9]{{{PIN_LENGTH}}}|[0-9]{{{LEGACY_PIN_LENGTH}}})", value
    ) is not None

def valid_new_pin(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch(rf"[0-9]{{{PIN_LENGTH}}}", value) is not None

class InvalidPinError(ValueError):
    """A chosen PIN is not exactly six digits."""

class DuplicatePinError(ValueError):
    """A saved guest already uses the chosen PIN."""

    def __init__(self, guest_id=None):
        super().__init__("PIN already assigned")
        self.guest_id = guest_id

def random_pin() -> str:
    return f"{secrets.randbelow(10**PIN_LENGTH):0{PIN_LENGTH}d}"

def digest_pin(pin: str, salt_hex: str) -> str:
    """One memory-hard derivation per login; never compare display ciphertext."""
    return hashlib.scrypt(pin.encode("ascii"), salt=bytes.fromhex(salt_hex),
                          n=2**15, r=8, p=1, maxmem=64*1024*1024).hex()

def match_pin(digest: str, guests: list[dict]) -> dict | None:
    result = None
    for guest in guests:
        if hmac.compare_digest(digest, guest["digest"]):
            result = guest
    return result

def allocate_pin(requested_pin: str | None, salt: str, active_guests: list[dict]) -> tuple[str, str]:
    """Generate or validate a unique six-digit PIN and return its hash."""
    manual = requested_pin not in (None, "")
    if manual and not valid_new_pin(requested_pin):
        raise InvalidPinError("PIN must be six digits")
    while True:
        pin = requested_pin if manual else random_pin()
        digest = digest_pin(pin, salt)
        match = match_pin(digest, active_guests)
        if match is None:
            return pin, digest
        if manual:
            raise DuplicatePinError(match.get("id"))

def encrypt_display_pin(pin: str, key: str) -> str:
    """Retain a recoverable encrypted copy solely for the admin interface."""
    if not valid_new_pin(pin):
        raise InvalidPinError("PIN must be six digits")
    return Fernet(key.encode("ascii")).encrypt(pin.encode("ascii")).decode("ascii")


def decrypt_display_pin(guest: dict, key: str | None) -> str | None:
    """Legacy hashed-only PINs cannot be recovered; corrupt ciphertext fails closed."""
    if not key or not guest.get("display_pin"):
        return None
    try:
        pin = Fernet(key.encode("ascii")).decrypt(guest["display_pin"].encode("ascii")).decode("ascii")
    except (InvalidToken, ValueError, TypeError, AttributeError):
        return None
    return pin if valid_new_pin(pin) else None


def grant_limits(days: int, uses: int, now: float) -> tuple[float | None, int | None]:
    """Zero explicitly means no time/use limit; store it as JSON null."""
    if type(days) is not int or type(uses) is not int or not 0 <= days <= MAX_VALIDITY_DAYS or not 0 <= uses <= 500:
        raise ValueError("Invalid guest limits")
    return (now + days * 86400 if days else None, uses if uses else None)

def eligible(guest: dict | None, now: float) -> bool:
    return bool(guest and (guest.get("starts") is None or guest["starts"] <= now)
                and (guest["expires"] is None or guest["expires"] > now)
                and (guest["remaining"] is None or guest["remaining"] > 0))

def consume_use(guest: dict) -> None:
    """Reserve one finite use. Unlimited grants still require audit logging."""
    if guest["remaining"] is not None:
        guest["remaining"] -= 1

class Limiter:
    """Bounded per-source and shared sliding-window limits.

    The global limiter bounds cost even if a caller changes source address.
    """
    def __init__(self, individual: int, total: int, window: float,
                 clock=time.monotonic):
        self.individual = individual
        self.total = total
        self.window = window
        self.clock = clock
        self.global_times = deque()
        self.by_peer: dict[str, deque] = defaultdict(deque)

    def allow(self, peer: str) -> bool:
        now = self.clock()
        cutoff = now - self.window
        for key in list(self.by_peer):
            q = self.by_peer[key]
            while q and q[0] <= cutoff:
                q.popleft()
            if not q:
                del self.by_peer[key]
        while self.global_times and self.global_times[0] <= cutoff:
            self.global_times.popleft()
        if len(self.global_times) >= self.total:
            return False
        q = self.by_peer.get(peer)
        if q is not None and len(q) >= self.individual:
            return False
        self.by_peer[peer].append(now)
        self.global_times.append(now)
        return True
