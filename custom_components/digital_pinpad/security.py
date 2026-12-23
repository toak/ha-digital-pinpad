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

from .const import PIN_LENGTH

PRIVATE_NETWORKS = tuple(ipaddress.ip_network(n) for n in (
    "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"
))

def detect_local_network(adapters) -> tuple[str, str] | None:
    """Suggest a private bind address and its actual interface subnet.

    Honor HA's enabled adapters, preferring a unique default-route address.
    Ambiguous or unsuitable configurations require explicit manual input.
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
    network: ipaddress.IPv4Network
    origin: str
    host: str

    def allows(self, peer: str) -> bool:
        try:
            return ipaddress.ip_address(peer) in self.network
        except ValueError:
            return False

def parse_network(bind: str, port: int, subnet: str, url: str) -> NetworkSettings:
    addr = ipaddress.IPv4Address(bind)
    net = ipaddress.IPv4Network(subnet, strict=True)
    if not any(addr in p for p in PRIVATE_NETWORKS):
        raise ValueError("Bind the server to a private IPv4 address.")
    if not any(net.subnet_of(p) for p in PRIVATE_NETWORKS):
        raise ValueError("Guest subnet must be private IPv4.")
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
    return NetworkSettings(str(addr), port, net, f"https://{host}", host)

def valid_pin(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch(rf"[0-9]{{{PIN_LENGTH}}}", value) is not None

def random_pin() -> str:
    return f"{secrets.randbelow(10**PIN_LENGTH):0{PIN_LENGTH}d}"

def digest_pin(pin: str, salt_hex: str) -> str:
    """One memory-hard derivation per login; no raw PIN persisted."""
    return hashlib.scrypt(pin.encode("ascii"), salt=bytes.fromhex(salt_hex),
                          n=2**15, r=8, p=1, maxmem=64*1024*1024).hex()

def match_pin(digest: str, guests: list[dict]) -> dict | None:
    result = None
    for guest in guests:
        if hmac.compare_digest(digest, guest["digest"]):
            result = guest
    return result

def eligible(guest: dict | None, now: float) -> bool:
    return bool(guest and guest["expires"] > now and guest["remaining"] > 0)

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
