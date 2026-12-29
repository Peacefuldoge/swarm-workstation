"""Offline formatter for exported collaboration metrics JSON."""

from __future__ import annotations

import json
import sys

from tools.validate_metrics import validate

FIELD_ORDER: tuple[str, ...] = (
    "members",
    "sessions",
    "messages",
    "peerMessages",
    "pending",
)


def format_metrics(text: str) -> str:
    """Validate metrics JSON and format the five fields in fixed order."""
    if not validate(text):
        raise ValueError("Invalid metrics JSON")

    data = json.loads(text)
    return "\n".join(f"{field}: {data[field]}" for field in FIELD_ORDER)


def main() -> int:
    """Read JSON from stdin, print formatted metrics or INVALID, and return exit status 0 or 1."""
    try:
        text = sys.stdin.read()
        formatted = format_metrics(text)
    except (OSError, UnicodeError, ValueError):
        print("INVALID")
        return 1

    print(formatted)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
