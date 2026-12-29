"""Calculate messages per member from validated collaboration metrics."""

import json

from tools.validate_metrics import validate


def metrics_load(text: str) -> float:
    """Return messages per member, or raise ValueError for invalid metrics."""
    if not validate(text):
        raise ValueError("Invalid metrics")

    data = json.loads(text)
    if data["members"] == 0:
        return 0.0
    return data["messages"] / data["members"]
