"""Convert validated collaboration metrics JSON to CSV."""

from __future__ import annotations

import json

from tools.validate_metrics import validate

FIELDS: tuple[str, ...] = (
    "members",
    "sessions",
    "messages",
    "peerMessages",
    "pending",
)


def metrics_csv(text: str) -> str:
    """Return two-line CSV for valid metrics JSON, or raise ValueError."""
    if not validate(text):
        raise ValueError("Invalid metrics JSON")

    data = json.loads(text)
    header = ",".join(FIELDS)
    values = ",".join(str(data[field]) for field in FIELDS)
    return f"{header}\n{values}\n"
