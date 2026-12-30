"""Unit tests for tools.metrics_env."""

from __future__ import annotations

import json
import unittest
from typing import Any

from tools.metrics_env import metrics_env


def _valid_payload(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "members": 3,
        "sessions": 4,
        "messages": 10,
        "peerMessages": 7,
        "pending": 2,
    }
    payload.update(overrides)
    return payload


class MetricsEnvTests(unittest.TestCase):
    def test_unordered_input_outputs_exact_five_lines_with_trailing_lf(self) -> None:
        raw = (
            '{"pending": 2, "messages": 10, "sessions": 4, '
            '"peerMessages": 7, "members": 3}'
        )
        expected = (
            "SWARM_MEMBERS=3\n"
            "SWARM_SESSIONS=4\n"
            "SWARM_MESSAGES=10\n"
            "SWARM_PEER_MESSAGES=7\n"
            "SWARM_PENDING=2\n"
        )
        result = metrics_env(raw)
        self.assertEqual(result, expected)
        self.assertTrue(result.endswith("\n"))
        self.assertNotIn("\r", result)
        self.assertEqual(len(result.splitlines()), 5)

    def test_zero_values(self) -> None:
        raw = (
            '{"peerMessages": 0, "pending": 0, "messages": 0, '
            '"sessions": 0, "members": 0}'
        )
        expected = (
            "SWARM_MEMBERS=0\n"
            "SWARM_SESSIONS=0\n"
            "SWARM_MESSAGES=0\n"
            "SWARM_PEER_MESSAGES=0\n"
            "SWARM_PENDING=0\n"
        )
        self.assertEqual(metrics_env(raw), expected)

    def test_equal_count_boundaries_and_surrounding_whitespace(self) -> None:
        raw = (
            '  \n {"pending": 5, "peerMessages": 5, "messages": 5, '
            '"members": 1, "sessions": 2} \n '
        )
        expected = (
            "SWARM_MEMBERS=1\n"
            "SWARM_SESSIONS=2\n"
            "SWARM_MESSAGES=5\n"
            "SWARM_PEER_MESSAGES=5\n"
            "SWARM_PENDING=5\n"
        )
        self.assertEqual(metrics_env(raw), expected)

    def test_invalid_json_raises_value_error(self) -> None:
        cases: list[tuple[str, Any]] = [
            ("empty_string", ""),
            ("whitespace_only", "   \n\t "),
            ("truncated_object", '{"members": 1'),
            (
                "trailing_comma",
                '{"members": 1, "sessions": 1, "messages": 1, "peerMessages": 0, "pending": 0,}',
            ),
            ("array_root", "[]"),
            ("number_root", "42"),
            ("string_root", '"metrics"'),
            ("null_root", "null"),
            ("bool_root", "true"),
            (
                "nan_constant",
                '{"members": NaN, "sessions": 0, "messages": 0, "peerMessages": 0, "pending": 0}',
            ),
            (
                "infinity_constant",
                '{"members": Infinity, "sessions": 0, "messages": 0, "peerMessages": 0, "pending": 0}',
            ),
            (
                "neg_infinity_constant",
                '{"members": -Infinity, "sessions": 0, "messages": 0, "peerMessages": 0, "pending": 0}',
            ),
            ("none_input", None),
            ("int_input", 123),
            ("dict_input", _valid_payload()),
        ]
        for label, raw in cases:
            with self.subTest(case=label):
                with self.assertRaises(ValueError):
                    metrics_env(raw)

    def test_duplicate_keys_raise_value_error(self) -> None:
        cases = [
            (
                "different_values",
                '{"members": 1, "members": 2, "sessions": 1, "messages": 2, "peerMessages": 1, "pending": 1}',
            ),
            (
                "identical_values",
                '{"members": 1, "sessions": 1, "messages": 2, "peerMessages": 1, "pending": 1, "pending": 1}',
            ),
        ]
        for label, raw in cases:
            with self.subTest(case=label):
                with self.assertRaises(ValueError):
                    metrics_env(raw)

    def test_field_constraints_raise_value_error(self) -> None:
        for field in ("members", "sessions", "messages", "peerMessages", "pending"):
            payload = _valid_payload()
            del payload[field]
            with self.subTest(missing=field):
                with self.assertRaises(ValueError):
                    metrics_env(json.dumps(payload))

        extra_cases = [
            ("empty_object", "{}"),
            ("extra_field", json.dumps(_valid_payload(extra=0))),
            (
                "wrong_case_field",
                json.dumps(
                    {
                        "members": 1,
                        "sessions": 1,
                        "messages": 1,
                        "peermessages": 0,
                        "pending": 0,
                    }
                ),
            ),
        ]
        for label, raw in extra_cases:
            with self.subTest(case=label):
                with self.assertRaises(ValueError):
                    metrics_env(raw)

    def test_type_constraints_raise_value_error(self) -> None:
        invalid_values: list[tuple[str, Any]] = [
            ("bool_true", True),
            ("bool_false", False),
            ("float_zero_fraction", 1.0),
            ("float_fraction", 1.5),
            ("string_digits", "1"),
            ("null_value", None),
            ("list_value", [1]),
            ("dict_value", {"value": 1}),
        ]
        for field in ("members", "sessions", "messages", "peerMessages", "pending"):
            for label, value in invalid_values:
                payload = _valid_payload(**{field: value})
                with self.subTest(field=field, value=label):
                    with self.assertRaises(ValueError):
                        metrics_env(json.dumps(payload))

        with self.subTest(case="scientific_notation_float"):
            raw = (
                '{"members": 1e2, "sessions": 1, "messages": 1, '
                '"peerMessages": 0, "pending": 0}'
            )
            with self.assertRaises(ValueError):
                metrics_env(raw)

    def test_count_constraints_raise_value_error(self) -> None:
        for field in ("members", "sessions", "messages", "peerMessages", "pending"):
            payload = _valid_payload(**{field: -1})
            with self.subTest(negative=field):
                with self.assertRaises(ValueError):
                    metrics_env(json.dumps(payload))

        bound_cases = [
            (
                "peer_messages_exceeds_messages",
                _valid_payload(messages=3, peerMessages=4, pending=0),
            ),
            (
                "pending_exceeds_messages",
                _valid_payload(messages=3, peerMessages=0, pending=4),
            ),
            (
                "both_exceed_messages",
                _valid_payload(messages=0, peerMessages=1, pending=1),
            ),
        ]
        for label, payload in bound_cases:
            with self.subTest(case=label):
                with self.assertRaises(ValueError):
                    metrics_env(json.dumps(payload))


if __name__ == "__main__":
    unittest.main()
