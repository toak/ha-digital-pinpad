"""PIN access schedules, using Home Assistant's local wall-clock timezone."""
from datetime import datetime
import re
from zoneinfo import ZoneInfo


def validate_schedule(value):
    """None means unrestricted; weekdays use Monday=0. Equal times mean all day."""
    if value is None:
        return None
    if not isinstance(value, dict) or set(value) != {"days", "start", "end"}:
        raise ValueError("Invalid schedule")
    days = value["days"]
    if (not isinstance(days, list) or not days or
            any(type(day) is not int or not 0 <= day <= 6 for day in days) or
            len(set(days)) != len(days)):
        raise ValueError("Invalid weekdays")
    for key in ("start", "end"):
        if not isinstance(value[key], str) or not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", value[key]):
            raise ValueError("Invalid access time")
    return {"days": sorted(days), "start": value["start"], "end": value["end"]}


def within_schedule(guest, now, zone):
    if guest.get("paused", False) is not False:
        return False
    try:
        schedule = validate_schedule(guest.get("schedule"))
        if schedule is None:
            return True
        local = datetime.fromtimestamp(now, ZoneInfo(zone))
    except (ValueError, KeyError, TypeError, OverflowError):
        return False
    day, clock = local.weekday(), local.strftime("%H:%M")
    start, end, days = schedule["start"], schedule["end"], schedule["days"]
    if start == end:
        return day in days
    if start < end:
        return day in days and start <= clock < end
    return (day in days and clock >= start) or ((day - 1) % 7 in days and clock < end)
