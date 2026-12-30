"""Private security policy, bounded audit trail and review reminders."""
import copy
import secrets
import time


from .openers import assigned_openers

DAY = 86400
CAP = 2000
DEFAULTS = dict(recoverable=True, recent_login=False, startup_hold=False,
                retention=90, interval=90)
EVENTS = frozenset("""
created edited pin_replaced paused resumed opener_changed revoked revoked_all
enabled disabled limits_cleared invalid_pin abuse_detected bell_approved
opening_failed network_changed alias_changed source_changed reveal share
share_visible policy_changed review_started reviewed startup_hold
""".split())


def initial_data():
    return {"salt": secrets.token_hex(32), "enabled": True, "guests": [], "log": [],
            "policy": {**DEFAULTS, "recoverable": False}}


def recent(connection):
    """Use HA's original normal session creation time, never access-token refresh."""
    token = getattr(connection.user, "refresh_tokens", {}).get(getattr(connection, "refresh_token_id", None))
    return bool(token and token.token_type == "normal" and
                0 <= time.time() - token.created_at.timestamp() <= 300)


def policy(data):
    return {**DEFAULTS, **data.get("policy", {})}


def valid(settings):
    return (isinstance(settings, dict) and settings.keys() == DEFAULTS.keys()
            and all(type(settings[k]) is type(v) for k, v in DEFAULTS.items())
            and 1 <= settings["retention"] <= 365 and 0 <= settings["interval"] <= 365)


def history(data):
    cutoff = time.time() - policy(data)["retention"] * DAY
    return [{"time": e["time"], "action": e["action"], "guest_id": e.get("guest_id", "")}
            for e in data.get("audit", [])[-CAP:]
            if e["time"] >= cutoff and e["action"] in EVENTS]


def record(data, action, guest_id=None):
    if action in EVENTS:
        events = history(data)
        events.append({"time": time.time(), "action": action, "guest_id": guest_id or ""})
        data["audit"] = events[-CAP:]
    if action in ("created", "edited", "pin_replaced", "opener_changed", "resumed", "network_changed"):
        data.pop("reviewed", None)


def hold(data):
    data["review_hold"] = True
    data["enabled"] = False
    data.pop("reviewed", None)


def startup(data, cfg):
    settings = policy(data)
    if not valid(settings):
        raise ValueError("Invalid security settings")
    if not settings["recoverable"]:
        data.pop("display_key", None)
        for guest in data["guests"]:
            guest.pop("display_pin", None)
    network = [cfg.get(k) for k in ("bind", "port", "subnet", "url", "additional_hosts")]
    if "audit_network" in data and data["audit_network"] != network:
        record(data, "network_changed")
    data["audit_network"] = network
    if settings["startup_hold"] and data["guests"]:
        hold(data)
        record(data, "startup_hold")
    if data.get("review_hold"):
        data["enabled"] = False
    data["audit"] = history(data)


def report(rt):
    data = rt.data
    settings = policy(data)
    now = time.time()
    warnings = []
    def check(condition, key):
        if condition:
            warnings.append(key)
    check(data.get("review_hold"), "Review required")
    check(not getattr(rt.network, "network", None), "No subnet restriction")
    check(getattr(rt.network, "bind", "") == "0.0.0.0", "All IPv4 interfaces")
    check(settings["recoverable"], "Recoverable PIN storage")
    tls = getattr(rt, "tls", None)
    check(tls and (tls.error or tls.expires.timestamp() < now + 14 * DAY), "Check TLS certificate")
    check(getattr(getattr(rt, "entry", None), "data", {}).get("bell_opener"), "Phone approval enabled")
    check(data["guests"] and settings["interval"] and
          now - data.get("reviewed", 0) >= DAY * settings["interval"], "Access review due")
    grants = []
    for g in data["guests"]:
        flags = []
        if g["expires"] is None:
            flags.append("Never expires")
        if g["remaining"] is None:
            flags.append("Unlimited openings")
        if len(rt.openers) > 1 and set(rt.openers).issubset(assigned_openers(g)):
            flags.append("All openers")
        stamp = g.get("last_used") or g.get("created")
        if not stamp:
            flags.append("Usage age unknown")
        elif stamp <= now - 90 * DAY:
            flags.append("Unused for 90 days")
        grants.append({"id": g["id"], "flags": flags})
    return dict(policy=settings, warnings=warnings, grants=grants,
                hold=bool(data.get("review_hold")), reviewed=data.get("reviewed"),
                revision=data.get("security_revision", 0))


async def change(rt, msg, fresh):
    async with rt.lock:
        data = copy.deepcopy(rt.data)
        if rt.closed or msg.get("confirm") is not True or msg.get("revision") != data.get("security_revision", 0):
            raise ValueError("Refresh before confirming")
        old = policy(data)
        if old["recent_login"] and not fresh:
            raise PermissionError
        action = msg["action"]
        if action == "set_policy":
            settings = msg.get("policy")
            if not valid(settings):
                raise ValueError("Invalid settings")
            if settings["recent_login"] and not fresh:
                raise PermissionError
            if old["recoverable"] and not settings["recoverable"]:
                if msg.get("erase") is not True:
                    raise ValueError("Confirm permanent removal")
                data.pop("display_key", None)
                for guest in data["guests"]:
                    guest.pop("display_pin", None)
            data["policy"] = settings.copy()
            record(data, "policy_changed")
        elif action == "start_review":
            hold(data)
            rt.sessions.clear()
            if getattr(rt, "bell", None):
                rt.bell.clear()
            record(data, "review_started")
        elif action == "finish_review":
            data["reviewed"] = time.time()
            data["review_hold"] = False
            record(data, "reviewed")
        else:
            raise ValueError("Unknown operation")
        await rt.write(data)


async def prune(rt):
    async with rt.lock:
        if not rt.closed and history(rt.data) != rt.data.get("audit", []):
            await rt.write({**rt.data, "audit": history(rt.data)})
