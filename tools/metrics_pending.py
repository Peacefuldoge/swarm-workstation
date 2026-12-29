"""Check whether exported collaboration metrics contain pending messages."""

import json

from tools.validate_metrics import validate


def metrics_pending(text: str) -> bool:
    """Return whether messages are pending, raising ValueError for invalid metrics."""
    if not validate(text):
        raise ValueError("Invalid metrics JSON")

    data = json.loads(text)
    return data["pending"] > 0
