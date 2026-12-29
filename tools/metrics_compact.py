"""Compact representation of validated collaboration metrics."""

from __future__ import annotations

import json

from tools.validate_metrics import validate


def metrics_compact(text: str) -> tuple[int, int, int, int, int]:
    """Validate metrics JSON and return its five counters in fixed order."""
    if not validate(text):
        raise ValueError("Invalid collaboration metrics")

    data = json.loads(text)
    return (
        data["members"],
        data["sessions"],
        data["messages"],
        data["peerMessages"],
        data["pending"],
    )
