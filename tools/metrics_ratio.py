"""Calculate ratios for validated collaboration metrics JSON."""

import json

from tools.validate_metrics import validate


def metrics_ratio(text: str) -> dict:
    """Return peer and pending message ratios or raise ValueError for invalid input."""
    if not validate(text):
        raise ValueError("Invalid metrics JSON")

    data = json.loads(text)
    messages = data["messages"]
    if messages == 0:
        return {"peerRatio": 0.0, "pendingRatio": 0.0}

    return {
        "peerRatio": data["peerMessages"] / messages,
        "pendingRatio": data["pending"] / messages,
    }
