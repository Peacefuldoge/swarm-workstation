"""Render validated collaboration metrics as an HTML table."""

import json

from tools.validate_metrics import validate


_FIELDS = ("members", "sessions", "messages", "peerMessages", "pending")


def metrics_html(text: str) -> str:
    """Return an HTML table for valid metrics, or raise ValueError."""
    if not validate(text):
        raise ValueError("Invalid metrics JSON")

    data = json.loads(text)
    headers = "".join(f"<th>{field}</th>" for field in _FIELDS)
    values = "".join(f"<td>{data[field]}</td>" for field in _FIELDS)
    return f"<table><tr>{headers}</tr><tr>{values}</tr></table>"
