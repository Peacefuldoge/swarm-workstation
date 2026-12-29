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


def _split_stdin_lines(raw: str) -> list[str]:
    """Split only on standard newline boundaries (\r\n, \n, or \r)."""
    lines: list[str] = []
    start = 0
    index = 0
    length = len(raw)
    while index < length:
        char = raw[index]
        if char == "\n":
            lines.append(raw[start:index])
            index += 1
            start = index
        elif char == "\r":
            lines.append(raw[start:index])
            index += 1
            if index < length and raw[index] == "\n":
                index += 1
            start = index
        else:
            index += 1
    if start < length:
        lines.append(raw[start:])
    return lines


def main() -> int:
    """Read one JSON batch per stdin line and print the summed JSON."""
    try:
        raw = sys.stdin.read()
    except (OSError, UnicodeError, ValueError):
        print("INVALID")
        return 1

    try:
        merged = merge_metrics(_split_stdin_lines(raw))
    except ValueError:
        print("INVALID")
        return 1

    try:
        output = json.dumps(merged, separators=(",", ":"))
    except (TypeError, ValueError, OverflowError):
        print("INVALID")
        return 1

    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
