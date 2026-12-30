"""Convert validated collaboration metrics JSON to .env assignments."""

from __future__ import annotations

import json

from tools.validate_metrics import validate

_FIELDS = (
    ("members", "SWARM_MEMBERS"),
    ("sessions", "SWARM_SESSIONS"),
    ("messages", "SWARM_MESSAGES"),
    ("peerMessages", "SWARM_PEER_MESSAGES"),
    ("pending", "SWARM_PENDING"),
)


def metrics_env(text: str) -> str:
    """Return SWARM_* .env lines for validated collaboration metrics JSON."""
    if not validate(text):
        raise ValueError("Invalid metrics JSON")

    data = json.loads(text)
    return "".join(f"{name}={data[field]}\n" for field, name in _FIELDS)
