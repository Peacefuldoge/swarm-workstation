"""Non-peer message metric derived from validated collaboration metrics JSON."""

import json

import tools.validate_metrics


def metrics_nonpeer(text: str) -> int:
    """Return messages minus peerMessages for valid metrics JSON text.

    Raises ValueError when text is not valid according to
    tools.validate_metrics.validate.
    """
    if not tools.validate_metrics.validate(text):
        raise ValueError("Invalid collaboration metrics JSON")

    data = json.loads(text)
    return data["messages"] - data["peerMessages"]
