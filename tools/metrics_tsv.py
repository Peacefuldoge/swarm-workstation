"""Convert validated collaboration metrics JSON to TSV."""

import json

from tools.validate_metrics import validate

_COLUMNS = ("members", "sessions", "messages", "peerMessages", "pending")


def metrics_tsv(text: str) -> str:
    """Return a TSV header and data row, or raise ValueError for invalid metrics."""
    if not validate(text):
        raise ValueError("Invalid metrics JSON")

    data = json.loads(text)
    header = "\t".join(_COLUMNS)
    row = "\t".join(str(data[column]) for column in _COLUMNS)
    return f"{header}\n{row}\n"
