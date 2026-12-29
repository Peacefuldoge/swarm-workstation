"""Unit tests for tools.metrics_density."""

from __future__ import annotations

import json
import unittest

from tools.metrics_density import metrics_density


def _make_payload(
    *,
    members: object = 3,
    sessions: object = 2,
    messages: object = 5,
    peer_messages: object = 2,
    pending: object = 1,
) -> str:
    return json.dumps(
        {
            "members": members,
            "sessions": sessions,
            "messages": messages,
            "peerMessages": peer_messages,
            "pending": pending,
        }
    )


class TestMetricsDensity(unittest.TestCase):
    def test_non_divisible_messages_per_session(self) -> None:
        result = metrics_density(_make_payload(sessions=2, messages=5, peer_messages=2, pending=1))
        self.assertIs(type(result), float)
        self.assertEqual(result, 2.5)

        repeating = metrics_density(_make_payload(sessions=3, messages=7, peer_messages=3, pending=2))
        self.assertIs(type(repeating), float)
        self.assertAlmostEqual(repeating, 7 / 3)

    def test_divisible_and_boundary_valid_metrics(self) -> None:
        result = metrics_density(_make_payload(sessions=3, messages=6, peer_messages=6, pending=6))
        self.assertIs(type(result), float)
        self.assertEqual(result, 2.0)

        zero_messages = metrics_density(
            _make_payload(members=1, sessions=4, messages=0, peer_messages=0, pending=0)
        )
        self.assertIs(type(zero_messages), float)
        self.assertEqual(zero_messages, 0.0)

    def test_zero_sessions_with_messages_returns_float_zero(self) -> None:
        result = metrics_density(
            _make_payload(members=2, sessions=0, messages=5, peer_messages=2, pending=1)
        )
        self.assertIs(type(result), float)
        self.assertEqual(result, 0.0)

        all_zero = metrics_density(
            _make_payload(members=0, sessions=0, messages=0, peer_messages=0, pending=0)
        )
        self.assertIs(type(all_zero), float)
        self.assertEqual(all_zero, 0.0)

    def test_invalid_json_raises_value_error(self) -> None:
        invalid_inputs = [
            "",
            "{invalid",
            "[]",
            "123",
            "null",
            '{"members": 1, "sessions": 1, "messages": 2, "peerMessages": 1, "pending": 0, "pending": 0}',
            '{"members": 1, "sessions": 1, "messages": NaN, "peerMessages": 0, "pending": 0}',
            '{"members": 1, "sessions": 1, "messages": Infinity, "peerMessages": 0, "pending": 0}',
        ]
        for raw in invalid_inputs:
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError):
                    metrics_density(raw)

        with self.assertRaises(ValueError):
            metrics_density(None)  # type: ignore[arg-type]

    def test_invalid_metrics_raises_value_error(self) -> None:
        invalid_payloads = [
            json.dumps({"members": 1, "sessions": 1, "messages": 2, "peerMessages": 1}),
            json.dumps(
                {
                    "members": 1,
                    "sessions": 1,
                    "messages": 2,
                    "peerMessages": 1,
                    "pending": 0,
                    "extra": 0,
                }
            ),
            _make_payload(members=-1),
            _make_payload(sessions=-1),
            _make_payload(messages=-1, peer_messages=0, pending=0),
            _make_payload(peer_messages=-1),
            _make_payload(pending=-1),
            '{"members": 1, "sessions": 2.0, "messages": 4, "peerMessages": 1, "pending": 0}',
            _make_payload(sessions=True),
            _make_payload(pending=False),
            _make_payload(messages="5"),
            _make_payload(members=None),
            _make_payload(messages=2, peer_messages=3, pending=0),
            _make_payload(messages=2, peer_messages=0, pending=3),
        ]
        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    metrics_density(payload)


if __name__ == "__main__":
    unittest.main()
