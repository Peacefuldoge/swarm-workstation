"""Unit tests for tools.metrics_jsonl."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from tools.metrics_jsonl import metrics_jsonl

EXPECTED_KEY_ORDER = [
    "members",
    "messages",
    "peerMessages",
    "pending",
    "sessions",
]


def _make_metrics_json(**overrides: object) -> str:
    payload: dict[str, object] = {
        "members": 3,
        "sessions": 2,
        "messages": 10,
        "peerMessages": 4,
        "pending": 1,
    }
    payload.update(overrides)
    return json.dumps(payload)


class TestMetricsJsonlValid(unittest.TestCase):
    """Tests for valid collaboration metrics conversion to JSON Lines."""

    def test_compact_sorted_single_jsonl_record(self) -> None:
        raw = '{"sessions": 2, "pending": 1, "members": 3, "messages": 10, "peerMessages": 4}'
        result = metrics_jsonl(raw)
        expected = '{"members":3,"messages":10,"peerMessages":4,"pending":1,"sessions":2}\n'

        self.assertEqual(result, expected)
        self.assertTrue(result.endswith("\n"))
        self.assertFalse(result.endswith("\n\n"))
        self.assertEqual(result.count("\n"), 1)
        self.assertEqual(len(result.splitlines()), 1)

        line = result[:-1]
        self.assertNotIn(" ", line)
        self.assertNotIn("\t", line)
        self.assertNotIn("\r", line)

        parsed = json.loads(line)
        self.assertEqual(list(parsed.keys()), EXPECTED_KEY_ORDER)
        self.assertEqual(
            parsed,
            {
                "members": 3,
                "messages": 10,
                "peerMessages": 4,
                "pending": 1,
                "sessions": 2,
            },
        )

    def test_different_input_key_orders_and_formatting_are_stable(self) -> None:
        expected = '{"members":3,"messages":10,"peerMessages":4,"pending":1,"sessions":2}\n'
        variants = [
            '{"members":3,"messages":10,"peerMessages":4,"pending":1,"sessions":2}',
            '{"sessions":2,"pending":1,"peerMessages":4,"messages":10,"members":3}',
            '{"pending": 1, "members": 3, "peerMessages": 4, "sessions": 2, "messages": 10}',
            (
                '  {\n'
                '    "peerMessages": 4,\n'
                '    "sessions": 2,\n'
                '    "pending": 1,\n'
                '    "members": 3,\n'
                '    "messages": 10\n'
                '  }  \n'
            ),
        ]

        for variant in variants:
            with self.subTest(variant=variant):
                self.assertEqual(metrics_jsonl(variant), expected)

    def test_zero_values(self) -> None:
        raw = '{"sessions": 0, "pending": 0, "peerMessages": 0, "messages": 0, "members": 0}'
        expected = '{"members":0,"messages":0,"peerMessages":0,"pending":0,"sessions":0}\n'
        self.assertEqual(metrics_jsonl(raw), expected)

    def test_boundary_equal_to_messages_and_large_integers(self) -> None:
        equal_counts = _make_metrics_json(
            members=5,
            sessions=1,
            messages=7,
            peerMessages=7,
            pending=7,
        )
        self.assertEqual(
            metrics_jsonl(equal_counts),
            '{"members":5,"messages":7,"peerMessages":7,"pending":7,"sessions":1}\n',
        )

        large = 10**12
        large_metrics = _make_metrics_json(
            members=large,
            sessions=large,
            messages=large,
            peerMessages=large,
            pending=large,
        )
        self.assertEqual(
            metrics_jsonl(large_metrics),
            (
                '{"members":1000000000000,"messages":1000000000000,'
                '"peerMessages":1000000000000,"pending":1000000000000,'
                '"sessions":1000000000000}\n'
            ),
        )


class TestMetricsJsonlInvalid(unittest.TestCase):
    """Tests ensuring invalid inputs raise ValueError."""

    def test_non_string_inputs_raise_value_error(self) -> None:
        valid_dict = {
            "members": 1,
            "sessions": 1,
            "messages": 1,
            "peerMessages": 0,
            "pending": 0,
        }
        invalid_inputs: list[object] = [
            None,
            0,
            42,
            1.5,
            True,
            False,
            [],
            valid_dict,
            json.dumps(valid_dict).encode("utf-8"),
        ]
        for value in invalid_inputs:
            with self.subTest(value_type=type(value).__name__, value=value):
                with self.assertRaises(ValueError):
                    metrics_jsonl(value)  # type: ignore[arg-type]

    def test_invalid_json_and_non_object_top_level_raise_value_error(self) -> None:
        valid = _make_metrics_json()
        invalid_texts = [
            "",
            "   \n\t ",
            "{",
            "{'members':0,'sessions':0,'messages':0,'peerMessages':0,'pending':0}",
            '{"members":0,"sessions":0,"messages":0,"peerMessages":0,"pending":0,}',
            valid + valid,
            valid + "\n" + valid,
            "[]",
            "123",
            '"metrics"',
            "null",
            "true",
            "false",
        ]
        for text in invalid_texts:
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    metrics_jsonl(text)

    def test_duplicate_keys_raise_value_error(self) -> None:
        duplicate_cases = [
            '{"members":1,"members":1,"sessions":1,"messages":1,"peerMessages":0,"pending":0}',
            '{"members":1,"sessions":1,"messages":2,"messages":3,"peerMessages":0,"pending":0}',
            '{"members":1,"sessions":1,"messages":2,"peerMessages":0,"pending":0,"pending":1}',
        ]
        for text in duplicate_cases:
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    metrics_jsonl(text)

    def test_float_values_and_json_constants_raise_value_error(self) -> None:
        invalid_cases = [
            '{"members":1.0,"sessions":1,"messages":2,"peerMessages":1,"pending":0}',
            '{"members":0.0,"sessions":0,"messages":0,"peerMessages":0,"pending":0}',
            '{"members":1,"sessions":1.5,"messages":2,"peerMessages":1,"pending":0}',
            '{"members":1,"sessions":1,"messages":1e2,"peerMessages":1,"pending":0}',
            '{"members":1,"sessions":1,"messages":1E0,"peerMessages":0,"pending":0}',
            '{"members":NaN,"sessions":1,"messages":2,"peerMessages":0,"pending":0}',
            '{"members":1,"sessions":Infinity,"messages":2,"peerMessages":0,"pending":0}',
            '{"members":1,"sessions":1,"messages":-Infinity,"peerMessages":0,"pending":0}',
        ]
        for text in invalid_cases:
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    metrics_jsonl(text)

    def test_missing_fields_raise_value_error(self) -> None:
        with self.subTest(missing="all"):
            with self.assertRaises(ValueError):
                metrics_jsonl("{}")

        base = {
            "members": 3,
            "sessions": 2,
            "messages": 10,
            "peerMessages": 4,
            "pending": 1,
        }
        for field in EXPECTED_KEY_ORDER:
            payload = dict(base)
            del payload[field]
            with self.subTest(missing=field):
                with self.assertRaises(ValueError):
                    metrics_jsonl(json.dumps(payload))

    def test_extra_and_wrong_case_fields_raise_value_error(self) -> None:
        invalid_cases = [
            _make_metrics_json(extra=0),
            _make_metrics_json(unknown="x"),
            '{"members":1,"sessions":1,"messages":2,"peermessages":0,"pending":0}',
            '{"Members":1,"sessions":1,"messages":2,"peerMessages":0,"pending":0}',
        ]
        for text in invalid_cases:
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    metrics_jsonl(text)

    def test_negative_values_raise_value_error(self) -> None:
        for field in EXPECTED_KEY_ORDER:
            with self.subTest(field=field):
                with self.assertRaises(ValueError):
                    metrics_jsonl(_make_metrics_json(**{field: -1}))

    def test_boolean_and_non_integer_values_raise_value_error(self) -> None:
        bad_values: list[object] = [True, False, None, "1", [], {}]
        for field in EXPECTED_KEY_ORDER:
            for bad_value in bad_values:
                with self.subTest(field=field, bad_value=bad_value):
                    with self.assertRaises(ValueError):
                        metrics_jsonl(_make_metrics_json(**{field: bad_value}))

    def test_counts_exceeding_messages_raise_value_error(self) -> None:
        invalid_cases = [
            _make_metrics_json(messages=10, peerMessages=11, pending=0),
            _make_metrics_json(messages=10, peerMessages=0, pending=11),
            _make_metrics_json(messages=10, peerMessages=11, pending=12),
            _make_metrics_json(messages=0, peerMessages=1, pending=0),
            _make_metrics_json(messages=0, peerMessages=0, pending=1),
        ]
        for text in invalid_cases:
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    metrics_jsonl(text)


if __name__ == "__main__":
    unittest.main()
