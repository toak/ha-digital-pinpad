"""Private per-grant preferences and aggregate activity."""
from datetime import datetime
from zoneinfo import ZoneInfo
import time

from .access import within_schedule
from .security import eligible
from .openers import resolve_guest_openers


def start_time(value, zone):
    if value in ("", None):
        return None
    if not isinstance(value, str) or len(value) != 16:
        raise ValueError("Invalid local start")
    local = datetime.strptime(value, "%Y-%m-%dT%H:%M")
    tz = ZoneInfo(zone)
    stamp = local.replace(tzinfo=tz).timestamp()
    if datetime.fromtimestamp(stamp, tz).replace(tzinfo=None) != local:
        raise ValueError("Nonexistent local time")
    if local.replace(tzinfo=tz, fold=1).timestamp() != stamp:
        raise ValueError("Ambiguous local time")
    return stamp


def preferences(guest, fields, zone):
    for key in ("notify_usage", "greet"):
        if key in fields:
            if type(fields[key]) is not bool:
                raise ValueError("Invalid preference")
            guest[key] = fields[key]
    if "starts" in fields:
        guest["starts"] = start_time(fields["starts"], zone)
    return max(guest.get("starts") or 0, time.time())


def check_range(guest):
    if guest.get("starts") is not None and guest["expires"] is not None and guest["starts"] >= guest["expires"]:
        raise ValueError("Start must precede expiry")


def active_count(rt):
    now = time.time()
    return sum(1 for g in rt.data["guests"] if eligible(g, now)
               and within_schedule(g, now, rt.timezone) and resolve_guest_openers(g, rt.openers))
