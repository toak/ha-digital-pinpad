"""Bounded persistent failed PIN attempt budgets. No raw IPs in storage."""
import hashlib
import hmac

WINDOW = 3600
MAX_HOUR = 30
MAX_FIVE_MIN = 18
PEER_FIVE_MIN = 6
COOLDOWN_AFTER = 3
COOLDOWN_SECONDS = 60


def peer_key(salt, peer):
    return hmac.new(bytes.fromhex(salt), b"pinpad-abuse-v1:" + peer.encode(), hashlib.sha256).hexdigest()


def recent_failures(data, now):
    # Future timestamps remain counted after a backward clock adjustment.
    failures = data.get("failed_checks", [])
    if not isinstance(failures, list):
        raise ValueError("Invalid attempt history")
    return [f for f in failures if f["time"] > now - WINDOW][-MAX_HOUR:]


def is_blocked(data, peer, now):
    failures = recent_failures(data, now)
    short = [f for f in failures if f["time"] > now - 300]
    own = [f for f in short if f["source"] == peer]
    return (len(failures) >= MAX_HOUR or len(short) >= MAX_FIVE_MIN or
            len(own) >= PEER_FIVE_MIN or
            (len(own) >= COOLDOWN_AFTER and own[-1]["time"] > now - COOLDOWN_SECONDS))


def record_failure(data, peer, now):
    """Return whether a new abuse threshold was reached; called only after admission."""
    failures = recent_failures(data, now)
    failures.append({"source": peer, "time": now})
    data["failed_checks"] = failures[-MAX_HOUR:]
    short = [f for f in failures if f["time"] > now - 300]
    own = sum(f["source"] == peer for f in short)
    # Once at each threshold (not on every blocked request).
    return own == COOLDOWN_AFTER or len(short) == MAX_FIVE_MIN or len(failures) == MAX_HOUR
