"""Export validated collaboration metrics as Java .properties text."""

from __future__ import annotations

import json

from tools.validate_metrics import validate

_FIELDS = ("members", "sessions", "messages", "peerMessages", "pending")


def metrics_properties(text: str) -> str:
    """Return metrics in fixed order with LF endings, or raise ValueError."""
    if not validate(text):
        raise ValueError("Invalid collaboration metrics JSON")

    data = json.loads(text)
    return "".join(f"{field}={data[field]:d}\n" for field in _FIELDS)
