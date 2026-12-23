"""Validate administrator-defined opening targets and validate per-grant opening permissions."""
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
        if "openers" not in guest:
            # Prior versions stored one target (or implicitly used the original).
            target = guest.get("opener", original_opener)
            guest["openers"] = [target] if _valid_entity(target, OPEN_DOMAINS) else []
            # Retain a safe single-target projection for older versions.
            guest["opener"] = guest["openers"][0] if guest["openers"] else ""
            changed = True
    return changed


def assigned_openers(guest: dict) -> tuple[str, ...]:
    """Read legacy or current permissions; malformed lists fail closed."""
    targets = guest.get("openers", [guest.get("opener")])
    if (not isinstance(targets, (list, tuple))
            or not all(_valid_entity(t, OPEN_DOMAINS) for t in targets)
            or len(set(targets)) != len(targets)):
        return ()
    return tuple(targets)


def resolve_guest_openers(guest: dict, allowed: tuple[str, ...]) -> tuple[str, ...]:
    """Never fall back to another opener when an assignment is removed."""
    return tuple(t for t in assigned_openers(guest) if t in allowed)


def validate_assignment(targets, allowed: tuple[str, ...]) -> tuple[str, ...]:
    """Require a nonempty unique selection of configured targets."""
    if not isinstance(targets, (list, tuple)) or not targets:
        raise InvalidOpenerError("Select at least one configured opener")
    if (not all(isinstance(t, str) and t in allowed for t in targets)
            or len(set(targets)) != len(targets)):
        raise InvalidOpenerError("Invalid opener selection")
    return tuple(t for t in allowed if t in targets)


def assign_openers(guest: dict, targets: tuple[str, ...]) -> None:
    guest["openers"] = list(targets)
    guest["opener"] = targets[0] if targets else ""


class InvalidOpenerError(ValueError):
    """The requested opener is not configured."""


class GuestNotFoundError(ValueError):
    """The PIN is no longer active."""
