"""Compute average messages per session from exported collaboration metrics JSON."""

from __future__ import annotations

import json

from tools.validate_metrics import validate


def metrics_density(text: str) -> float:
    """Return messages / sessions for valid metrics JSON, or 0.0 when sessions is zero."""
    if not validate(text):
        raise ValueError("Invalid metrics JSON")
    data = json.loads(text)
    sessions = data["sessions"]
    if sessions == 0:
        return 0.0
    return data["messages"] / sessions
