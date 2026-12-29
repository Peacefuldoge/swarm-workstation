"""Aggregate validated collaboration metric batches."""

from __future__ import annotations

import json
import sys

from tools.validate_metrics import validate

_METRIC_FIELDS: tuple[str, ...] = (
    "members",
    "sessions",
    "messages",
    "peerMessages",
    "pending",
)


def merge_metrics(texts: list[str]) -> dict[str, int]:
    """Sum the five metrics across non-overlapping JSON batches.

    Every batch must be a raw JSON string accepted by
    tools.validate_metrics.validate. An empty batch list is invalid.
    """
    if not isinstance(texts, list) or not texts:
        raise ValueError("At least one metrics batch is required")

    totals = {field: 0 for field in _METRIC_FIELDS}
    for text in texts:
        if not validate(text):
            raise ValueError("Invalid metrics JSON")
        data = json.loads(text)
        for field in _METRIC_FIELDS:
            totals[field] += data[field]
    return totals


def main() -> int:
    """Read one JSON batch per stdin line and print the summed JSON."""
    try:
        raw = sys.stdin.read()
    except (OSError, UnicodeError, ValueError):
        print("INVALID")
        return 1

    try:
        merged = merge_metrics(raw.splitlines())
    except ValueError:
        print("INVALID")
        return 1

    print(json.dumps(merged, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
