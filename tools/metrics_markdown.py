"""Render validated collaboration metrics as a Markdown table."""

import json

from tools.validate_metrics import validate


_FIELDS = ("members", "sessions", "messages", "peerMessages", "pending")


def metrics_markdown(text: str) -> str:
    """Return a Markdown table or raise ValueError for invalid metrics."""
    if not validate(text):
        raise ValueError("Invalid metrics JSON")

    data = json.loads(text)
    rows = ["| Field | Value |", "| --- | --- |"]
    rows.extend(f"| {field} | {data[field]} |" for field in _FIELDS)
    return "\n".join(rows)
