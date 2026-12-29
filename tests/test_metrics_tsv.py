"""Unit tests for tools.metrics_tsv."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from tools.metrics_tsv import metrics_tsv

EXPECTED_HEADER = "members\tsessions\tmessages\tpeerMessages\tpending"
BASE_METRICS: dict[str, int] = {
    "members": 4,
    "sessions": 7,
    "messages": 25,
    "peerMessages": 10,
    "pending": 3,
}


class MetricsTsvTests(unittest.TestCase):
    """Tests for metrics_tsv conversion and input validation."""

    def test_valid_metrics_output_format(self) -> None:
        text = json.dumps(BASE_METRICS)
        result = metrics_tsv(text)

        self.assertEqual(result, f"{EXPECTED_HEADER}\n4\t7\t25\t10\t3\n")
        lines = result.splitlines(keepends=True)
        self.assertEqual(len(lines), 2)
        self.assertTrue(
            all(line.endswith("\n") and not line.endswith("\r\n") for line in lines)
        )
        self.assertEqual(lines[0], f"{EXPECTED_HEADER}\n")
        self.assertEqual(lines[1], "4\t7\t25\t10\t3\n")

    def test_valid_metrics_preserves_column_order_regardless_of_input_key_order(
        self,
    ) -> None:
        reordered_inputs = [
            '{"pending": 3, "peerMessages": 10, "messages": 25, "sessions": 7, "members": 4}',
            '{"messages": 25, "members": 4, "pending": 3, "sessions": 7, "peerMessages": 10}',
        ]
        expected = f"{EXPECTED_HEADER}\n4\t7\t25\t10\t3\n"
        for text in reordered_inputs:
            with self.subTest(text=text):
                self.assertEqual(metrics_tsv(text), expected)

    def test_valid_metrics_boundary_and_whitespace_inputs(self) -> None:
        cases = [
            (
                '{"members": 0, "sessions": 0, "messages": 0, "peerMessages": 0, "pending": 0}',
                f"{EXPECTED_HEADER}\n0\t0\t0\t0\t0\n",
            ),
            (
                '{"members": 2, "sessions": 1, "messages": 12, "peerMessages": 12, "pending": 12}',
                f"{EXPECTED_HEADER}\n2\t1\t12\t12\t12\n",
            ),
            (
                '{\n  "pending": 999999,\n  "messages": 1000000,\n  "sessions": 500,\n  "peerMessages": 888888,\n  "members": 42\n}\n',
                f"{EXPECTED_HEADER}\n42\t500\t1000000\t888888\t999999\n",
            ),
        ]
        for text, expected in cases:
            with self.subTest(text=text):
                self.assertEqual(metrics_tsv(text), expected)

    def test_rejects_non_string_inputs(self) -> None:
        invalid_inputs: list[Any] = [
            None,
            123,
            3.14,
            True,
            b'{"members": 1, "sessions": 1, "messages": 1, "peerMessages": 0, "pending": 0}',
            dict(BASE_METRICS),
            [BASE_METRICS],
        ]
        for value in invalid_inputs:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    metrics_tsv(value)

    def test_rejects_invalid_json_and_non_object_roots(self) -> None:
        invalid_texts = [
            "",
            "   \n\t  ",
            "{",
            '{"members": 1, "sessions": 1, "messages": 1, "peerMessages": 0, "pending": 0,}',
            "{'members': 1, 'sessions': 1, 'messages': 1, 'peerMessages': 0, 'pending': 0}",
            '{"members": 1, "sessions": 1, "messages": 1, "peerMessages": 0, "pending": 0} trailing',
            "[]",
            "123",
            "null",
            '"metrics"',
            "true",
        ]
        for text in invalid_texts:
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    metrics_tsv(text)

    def test_rejects_duplicate_keys(self) -> None:
        duplicate_inputs = [
            '{"members": 1, "members": 2, "sessions": 1, "messages": 5, "peerMessages": 2, "pending": 1}',
            '{"members": 1, "sessions": 1, "messages": 5, "peerMessages": 2, "pending": 1, "pending": 1}',
        ]
        for text in duplicate_inputs:
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    metrics_tsv(text)

    def test_rejects_float_and_constant_values(self) -> None:
        invalid_texts = [
            '{"members": 1.0, "sessions": 1, "messages": 5, "peerMessages": 2, "pending": 1}',
            '{"members": 1, "sessions": 1.5, "messages": 5, "peerMessages": 2, "pending": 1}',
            '{"members": 1, "sessions": 1, "messages": 1e2, "peerMessages": 2, "pending": 1}',
            '{"members": 1, "sessions": 1, "messages": 5, "peerMessages": 0.0, "pending": 1}',
            '{"members": NaN, "sessions": 1, "messages": 5, "peerMessages": 2, "pending": 1}',
            '{"members": Infinity, "sessions": 1, "messages": 5, "peerMessages": 2, "pending": 1}',
            '{"members": -Infinity, "sessions": 1, "messages": 5, "peerMessages": 2, "pending": 1}',
        ]
        for text in invalid_texts:
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    metrics_tsv(text)

    def test_rejects_missing_or_extra_fields(self) -> None:
        with self.subTest(case="empty_object"):
            with self.assertRaises(ValueError):
                metrics_tsv("{}")

        for field in BASE_METRICS:
            missing = dict(BASE_METRICS)
            del missing[field]
            with self.subTest(missing=field):
                with self.assertRaises(ValueError):
                    metrics_tsv(json.dumps(missing))

        extra = dict(BASE_METRICS)
        extra["extra"] = 0
        with self.subTest(case="extra_field"):
            with self.assertRaises(ValueError):
                metrics_tsv(json.dumps(extra))

    def test_rejects_negative_values(self) -> None:
        for field in BASE_METRICS:
            payload = dict(BASE_METRICS)
            payload[field] = -1
            with self.subTest(field=field):
                with self.assertRaises(ValueError):
                    metrics_tsv(json.dumps(payload))

    def test_rejects_bool_and_non_integer_values(self) -> None:
        for field in BASE_METRICS:
            for bad_value in (True, False, "1", None, [], {}):
                payload: dict[str, Any] = dict(BASE_METRICS)
                payload[field] = bad_value
                with self.subTest(field=field, bad_value=bad_value):
                    with self.assertRaises(ValueError):
                        metrics_tsv(json.dumps(payload))

    def test_rejects_counts_exceeding_messages(self) -> None:
        cases = [
            {"members": 2, "sessions": 1, "messages": 5, "peerMessages": 6, "pending": 0},
            {"members": 2, "sessions": 1, "messages": 5, "peerMessages": 0, "pending": 6},
            {"members": 2, "sessions": 1, "messages": 5, "peerMessages": 6, "pending": 6},
            {"members": 1, "sessions": 1, "messages": 0, "peerMessages": 1, "pending": 0},
            {"members": 1, "sessions": 1, "messages": 0, "peerMessages": 0, "pending": 1},
        ]
        for payload in cases:
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    metrics_tsv(json.dumps(payload))


if __name__ == "__main__":
    unittest.main()
