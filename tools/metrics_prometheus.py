"""Format exported collaboration metrics as Prometheus text."""

from __future__ import annotations

import json

from tools.validate_metrics import validate


def metrics_prometheus(text: str) -> str:
    """Return five LF-terminated metric lines or raise ValueError for invalid input."""
    if not validate(text):
        raise ValueError("Invalid metrics JSON")

    data = json.loads(text)
    return (
        f"swarm_members {data['members']:d}\n"
        f"swarm_sessions {data['sessions']:d}\n"
        f"swarm_messages {data['messages']:d}\n"
        f"swarm_peer_messages {data['peerMessages']:d}\n"
        f"swarm_pending {data['pending']:d}\n"
    )
