"""Normalize only explicitly authorized physical status entities."""
import re

_DOMAINS = {"cover", "lock", "binary_sensor"}


def valid_state_source(entity):
    return (isinstance(entity, str) and re.fullmatch(r"[a-z0-9_]+\.[a-z0-9_]+", entity) is not None
            and entity.split(".", 1)[0] in _DOMAINS)


def normalize_state(entity, state):
    if state is None:
        return "unavailable"
    raw = state.state
    if raw in ("unknown", "unavailable"):
        return raw
    domain = entity.split(".", 1)[0]
    if domain == "binary_sensor":
        return {"on": "open", "off": "closed"}.get(raw, "unknown")
    if domain == "cover" and raw in ("open", "closed", "opening", "closing"):
        return raw
    if domain == "lock" and raw in ("locked", "unlocked", "locking", "unlocking", "jammed"):
        return raw
    return "unknown"
