import json

from tools.validate_metrics import validate


_FIELDS = ("members", "sessions", "messages", "peerMessages", "pending")


def metrics_yaml(text: str) -> str:
    if not validate(text):
        raise ValueError("Invalid metrics JSON")

    data = json.loads(text)
    return "".join(f"{key}: {data[key]}\n" for key in _FIELDS)
