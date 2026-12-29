"""Unit tests for tools.metrics_nonpeer."""

from __future__ import annotations

import json
import unittest

from tools.metrics_nonpeer import metrics_nonpeer


def _make_payload(
    *,
    members: object = 3,
    sessions: object = 2,
    messages: object = 10,
    peer_messages: object = 4,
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


class TestMetricsNonpeer(unittest.TestCase):
    def test_normal_difference(self) -> None:
        result = metrics_nonpeer(_make_payload(messages=10, peer_messages=3, pending=2))
        self.assertIs(type(result), int)
        self.assertEqual(result, 7)

    def test_no_peer_messages(self) -> None:
        result = metrics_nonpeer(_make_payload(messages=6, peer_messages=0, pending=1))
        self.assertEqual(result, 6)

    def test_all_peer_messages(self) -> None:
        result = metrics_nonpeer(_make_payload(messages=8, peer_messages=8, pending=0))
        self.assertEqual(result, 0)

    def test_zero_messages(self) -> None:
        for members, sessions in ((0, 0), (5, 2)):
            with self.subTest(members=members, sessions=sessions):
                payload = _make_payload(
                    members=members,
                    sessions=sessions,
                    messages=0,
                    peer_messages=0,
                    pending=0,
                )
                self.assertEqual(metrics_nonpeer(payload), 0)

    def test_invalid_json_raises_value_error(self) -> None:
        invalid_inputs = [
            "",
            "{",
            '{"members": 1, "sessions": 1, "messages": 2, "peerMessages": 1, "pending": 0',
            "[]",
            "null",
            '"not an object"',
        ]
        for text in invalid_inputs:
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    metrics_nonpeer(text)

    def test_duplicate_keys_raise_value_error(self) -> None:
        duplicate_inputs = [
            '{"members": 1, "sessions": 1, "messages": 5, "messages": 6, "peerMessages": 2, "pending": 0}',
            '{"members": 1, "sessions": 1, "messages": 5, "peerMessages": 2, "peerMessages": 2, "pending": 0}',
        ]
        for text in duplicate_inputs:
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    metrics_nonpeer(text)

    def test_peer_messages_exceeds_messages_raises_value_error(self) -> None:
        cases = [
            (3, 4),
            (0, 1),
        ]
        for messages, peer_messages in cases:
            with self.subTest(messages=messages, peer_messages=peer_messages):
                payload = _make_payload(
                    messages=messages,
                    peer_messages=peer_messages,
                    pending=0,
                )
                with self.assertRaises(ValueError):
                    metrics_nonpeer(payload)

    def test_boolean_values_raise_value_error(self) -> None:
        bool_payloads = [
            _make_payload(members=True, messages=2, peer_messages=1, pending=0),
            _make_payload(sessions=False, messages=2, peer_messages=1, pending=0),
            _make_payload(messages=True, peer_messages=0, pending=0),
            _make_payload(messages=2, peer_messages=False, pending=0),
            _make_payload(messages=2, peer_messages=1, pending=True),
        ]
        for payload in bool_payloads:
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    metrics_nonpeer(payload)

    def test_other_invalid_metrics_raise_value_error(self) -> None:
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
            _make_payload(messages=2, peer_messages=-1, pending=0),
            '{"members": 1, "sessions": 1, "messages": 2.0, "peerMessages": 1, "pending": 0}',
            _make_payload(messages=2, peer_messages=1, pending=3),
            None,
            123,
        ]
        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    metrics_nonpeer(payload)  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
