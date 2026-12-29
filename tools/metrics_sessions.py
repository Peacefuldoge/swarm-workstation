"""Calculate sessions per member from validated metrics JSON."""

import json

from tools.validate_metrics import validate


def metrics_sessions(text: str) -> float:
    """Return sessions per member, raising ValueError for invalid metrics."""
    if not validate(text):
        raise ValueError("Invalid metrics JSON")

    data = json.loads(text)
    if data["members"] == 0:
        return 0.0
    return data["sessions"] / data["members"]
