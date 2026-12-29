"""Convert validated collaboration metrics to a single JSON Lines record."""

import json

from tools.validate_metrics import validate


def metrics_jsonl(text: str) -> str:
    """Return a compact, sorted JSON Lines record or raise ValueError."""
    if not validate(text):
        raise ValueError("Invalid metrics JSON")

    data = json.loads(text)
    return json.dumps(data, sort_keys=True, separators=(",", ":")) + "\n"
