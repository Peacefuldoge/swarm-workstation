"""Compare two validated collaboration metrics JSON snapshots."""

from __future__ import annotations

import json
import sys

from tools.validate_metrics import validate


FIELDS = ("members", "sessions", "messages", "peerMessages", "pending")


def compare_metrics(before: str, after: str) -> dict[str, int]:
    """Return signed changes from before to after, raising ValueError for invalid input."""
    if not isinstance(before, str) or not isinstance(after, str):
        raise ValueError("Metrics snapshots must be strings")
    if not validate(before) or not validate(after):
        raise ValueError("Invalid metrics snapshot")

    previous = json.loads(before)
    current = json.loads(after)
    return {field: current[field] - previous[field] for field in FIELDS}


def main() -> int:
    """Read exactly two JSON lines and print their signed changes or INVALID."""
    try:
        text = sys.stdin.read().replace("\r\n", "\n")
        if "\r" in text:
            raise ValueError("Invalid line ending")
        before, after = text.removesuffix("\n").split("\n")
        output = json.dumps(compare_metrics(before, after))
    except (OSError, UnicodeError, ValueError, RecursionError):
        print("INVALID")
        return 1

    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
