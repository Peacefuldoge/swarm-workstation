"""Offline validator for exported collaboration metrics JSON."""

from __future__ import annotations

import json
import sys
from typing import NoReturn

REQUIRED_FIELDS: frozenset[str] = frozenset(
    {
        "members",
        "sessions",
        "messages",
        "peerMessages",
        "pending",
    }
)


def _reject_constant(_value: str) -> NoReturn:
    raise ValueError("Unsupported JSON constant")


def _reject_float(_value: str) -> NoReturn:
    raise ValueError("Floating-point values are not allowed")


def _reject_duplicate_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def validate(text: str) -> bool:
    """Return True iff text is valid JSON for the five required metrics fields."""
    if not isinstance(text, str):
        return False

    try:
        data = json.loads(
            text,
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_constant,
            parse_float=_reject_float,
        )
    except (ValueError, RecursionError):
        return False

    if not isinstance(data, dict):
        return False

    if data.keys() != REQUIRED_FIELDS:
        return False

    for field in REQUIRED_FIELDS:
        value = data[field]
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            return False

    messages = data["messages"]
    if data["peerMessages"] > messages or data["pending"] > messages:
        return False

    return True


def main() -> int:
    """Read JSON from stdin, print OK or INVALID, and return exit status 0 or 1."""
    try:
        text = sys.stdin.read()
    except (OSError, UnicodeError):
        print("INVALID")
        return 1

    if validate(text):
        print("OK")
        return 0

    print("INVALID")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
