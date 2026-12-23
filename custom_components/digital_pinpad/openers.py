"""Validate administrator-defined opening targets and bind each grant to one."""
from __future__ import annotations

import re

from .const import BELL_DOMAINS, OPEN_DOMAINS

_ENTITY_ID = re.compile(r"[a-z0-9_]+\.[a-z0-9_]+")


def _valid_entity(value, domains):
    return (isinstance(value, str) and _ENTITY_ID.fullmatch(value) is not None
            and value.split(".", 1)[0] in domains)


def configured_openers(config: dict) -> tuple[str, ...]:
    """The first target is the original/default opener; all must be distinct."""
    primary = config.get("door")
    extra = config.get("additional_openers", [])
    bell = config.get("bell")
    if extra is None:
        extra = []
    if not isinstance(extra, (list, tuple)):
        raise ValueError("Invalid additional openers")
    openers = (primary, *extra)
    if (not all(_valid_entity(opener, OPEN_DOMAINS) for opener in openers)
            or not _valid_entity(bell, BELL_DOMAINS)
            or len(set(openers)) != len(openers)
            or bell in openers):
        raise ValueError("Invalid or duplicate opening targets")
    return openers


def bind_legacy_guests(data: dict, original_opener: str) -> bool:
    """Persist the original target once; never remap an existing assignment."""
    if not _valid_entity(original_opener, OPEN_DOMAINS):
        raise ValueError("Invalid original opener")
    changed = False
    for guest in data["guests"]:
        if "opener" not in guest:
            guest["opener"] = original_opener
            changed = True
    return changed


def resolve_guest_opener(guest: dict, allowed: tuple[str, ...]) -> str | None:
    """No fallback: removed or malformed assignments cannot open anything."""
    target = guest.get("opener")
    return target if isinstance(target, str) and target in allowed else None


class InvalidOpenerError(ValueError):
    """The requested opener is not configured."""


class GuestNotFoundError(ValueError):
    """The PIN is no longer active."""
