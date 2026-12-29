"""Unit tests for tools.metrics_ratio."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from tools.metrics_ratio import metrics_ratio


def _make_payload(
    *,
    members: object = 5,
    sessions: object = 3,
    messages: object = 10,
    peer_messages: object = 4,
    pending: object = 2,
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


class TestMetricsRatio(unittest.TestCase):
    def test_valid_exact_ratios(self) -> None:
        cases = [
            (
                _make_payload(members=5, sessions=3, messages=4, peer_messages=3, pending=1),
                {"peerRatio": 0.75, "pendingRatio": 0.25},
            ),
            (
                _make_payload(members=10, sessions=4, messages=3, peer_messages=1, pending=2),
                {"peerRatio": 1 / 3, "pendingRatio": 2 / 3},
            ),
            (
                _make_payload(members=0, sessions=0, messages=10, peer_messages=0, pending=0),
                {"peerRatio": 0.0, "pendingRatio": 0.0},
            ),
            (
                _make_payload(members=2, sessions=1, messages=7, peer_messages=7, pending=7),
                {"peerRatio": 1.0, "pendingRatio": 1.0},
            ),
            (
                _make_payload(
                    members=1000,
                    sessions=500,
                    messages=1_000_000,
                    peer_messages=250_000,
                    pending=500_000,
                ),
                {"peerRatio": 0.25, "pendingRatio": 0.5},
            ),
            (
                ' \n { "pending" : 1 , "peerMessages" : 2 , "messages" : 8 , "sessions" : 1 , "members" : 2 } \t ',
                {"peerRatio": 0.25, "pendingRatio": 0.125},
            ),
        ]
        for payload, expected in cases:
            with self.subTest(payload=payload):
                result = metrics_ratio(payload)
                self.assertIsInstance(result, dict)
                self.assertEqual(set(result.keys()), {"peerRatio", "pendingRatio"})
                self.assertIs(type(result["peerRatio"]), float)
                self.assertIs(type(result["pendingRatio"]), float)
                self.assertEqual(result, expected)

    def test_zero_messages_returns_zero_floats(self) -> None:
        cases = [
            _make_payload(members=0, sessions=0, messages=0, peer_messages=0, pending=0),
            _make_payload(members=6, sessions=2, messages=0, peer_messages=0, pending=0),
        ]
        for payload in cases:
            with self.subTest(payload=payload):
                result = metrics_ratio(payload)
                self.assertEqual(result, {"peerRatio": 0.0, "pendingRatio": 0.0})
                self.assertIs(type(result["peerRatio"]), float)
                self.assertIs(type(result["pendingRatio"]), float)

    def test_non_str_inputs_raise_value_error(self) -> None:
        invalid_inputs: list[object] = [
            None,
            0,
            42,
            3.14,
            True,
            False,
            [],
            {"members": 1, "sessions": 1, "messages": 1, "peerMessages": 0, "pending": 0},
            b'{"members":1,"sessions":1,"messages":1,"peerMessages":0,"pending":0}',
        ]
        for bad_input in invalid_inputs:
            with self.subTest(bad_input=bad_input):
                with self.assertRaises(ValueError):
                    metrics_ratio(bad_input)  # type: ignore[arg-type]

    def test_invalid_json_and_constants_raise_value_error(self) -> None:
        invalid_payloads = [
            "",
            "   ",
            "{",
            "{'members': 1, 'sessions': 1, 'messages': 2, 'peerMessages': 1, 'pending': 0}",
            '{"members":1,"sessions":1,"messages":2,"peerMessages":1,"pending":0,}',
            '{"members":1,"sessions":1,"messages":2,"peerMessages":1,"pending":0} extra',
            '{"members":NaN,"sessions":1,"messages":2,"peerMessages":1,"pending":0}',
            '{"members":Infinity,"sessions":1,"messages":2,"peerMessages":1,"pending":0}',
            '{"members":-Infinity,"sessions":1,"messages":2,"peerMessages":1,"pending":0}',
        ]
        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    metrics_ratio(payload)

    def test_non_object_json_root_raises_value_error(self) -> None:
        for payload in ("[]", "[1, 2, 3]", "0", '"metrics"', "null", "true"):
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    metrics_ratio(payload)

    def test_duplicate_keys_raise_value_error(self) -> None:
        payloads = [
            '{"members":1,"members":2,"sessions":1,"messages":4,"peerMessages":2,"pending":1}',
            '{"members":1,"sessions":1,"messages":4,"messages":5,"peerMessages":2,"pending":1}',
            '{"members":1,"sessions":1,"messages":4,"peerMessages":1,"peerMessages":2,"pending":1}',
            '{"members":1,"sessions":1,"messages":4,"peerMessages":2,"pending":1,"pending":1}',
        ]
        for payload in payloads:
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    metrics_ratio(payload)

    def test_float_values_raise_value_error(self) -> None:
        payloads = [
            '{"members":1.0,"sessions":1,"messages":4,"peerMessages":2,"pending":1}',
            '{"members":1,"sessions":1.5,"messages":4,"peerMessages":2,"pending":1}',
            '{"members":1,"sessions":1,"messages":4.0,"peerMessages":2,"pending":1}',
            '{"members":1,"sessions":1,"messages":4,"peerMessages":2.0,"pending":1}',
            '{"members":1,"sessions":1,"messages":4,"peerMessages":2,"pending":0.0}',
            '{"members":1,"sessions":1,"messages":1e2,"peerMessages":2,"pending":1}',
            '{"members":1E0,"sessions":1,"messages":4,"peerMessages":2,"pending":1}',
        ]
        for payload in payloads:
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    metrics_ratio(payload)

    def test_missing_or_extra_fields_raise_value_error(self) -> None:
        base = {
            "members": 5,
            "sessions": 3,
            "messages": 10,
            "peerMessages": 4,
            "pending": 2,
        }
        with self.subTest(case="empty_object"):
            with self.assertRaises(ValueError):
                metrics_ratio("{}")

        for field in base:
            incomplete = dict(base)
            del incomplete[field]
            with self.subTest(missing=field):
                with self.assertRaises(ValueError):
                    metrics_ratio(json.dumps(incomplete))

        with self.subTest(case="extra_field"):
            extra = dict(base, extra=0)
            with self.assertRaises(ValueError):
                metrics_ratio(json.dumps(extra))

        with self.subTest(case="wrong_case_field"):
            wrong_case = dict(base)
            del wrong_case["peerMessages"]
            wrong_case["peermessages"] = 4
            with self.assertRaises(ValueError):
                metrics_ratio(json.dumps(wrong_case))

    def test_negative_values_raise_value_error(self) -> None:
        base = {
            "members": 5,
            "sessions": 3,
            "messages": 10,
            "peerMessages": 4,
            "pending": 2,
        }
        for field in base:
            payload = dict(base)
            payload[field] = -1
            with self.subTest(negative_field=field):
                with self.assertRaises(ValueError):
                    metrics_ratio(json.dumps(payload))

    def test_bool_and_non_int_values_raise_value_error(self) -> None:
        base = {
            "members": 5,
            "sessions": 3,
            "messages": 10,
            "peerMessages": 4,
            "pending": 2,
        }
        for field in base:
            for bad_value in (True, False, None, "1", [1], {}):
                payload = dict(base)
                payload[field] = bad_value
                with self.subTest(field=field, bad_value=bad_value):
                    with self.assertRaises(ValueError):
                        metrics_ratio(json.dumps(payload))

    def test_counts_greater_than_messages_raise_value_error(self) -> None:
        cases = [
            _make_payload(messages=0, peer_messages=1, pending=0),
            _make_payload(messages=0, peer_messages=0, pending=1),
            _make_payload(messages=5, peer_messages=6, pending=0),
            _make_payload(messages=5, peer_messages=0, pending=6),
            _make_payload(messages=5, peer_messages=6, pending=6),
        ]
        for payload in cases:
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    metrics_ratio(payload)

    def test_reuses_validate_metrics_validator(self) -> None:
        payload = _make_payload(messages=4, peer_messages=2, pending=1)
        with patch("tools.metrics_ratio.validate", return_value=False) as mock_validate:
            with self.assertRaises(ValueError):
                metrics_ratio(payload)
            mock_validate.assert_called_once_with(payload)


if __name__ == "__main__":
    unittest.main()
