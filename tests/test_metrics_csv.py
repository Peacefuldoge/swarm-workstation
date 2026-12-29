"""Unit tests for tools.metrics_csv."""

from __future__ import annotations

import unittest

from tools.metrics_csv import metrics_csv

EXPECTED_HEADER = "members,sessions,messages,peerMessages,pending"


class MetricsCsvTest(unittest.TestCase):
    """Tests for metrics_csv conversion and validation."""

    def test_unordered_keys_and_exact_two_line_lf_format(self) -> None:
        payload = (
            '{\n'
            '  "pending": 2,\n'
            '  "messages": 10,\n'
            '  "members": 3,\n'
            '  "peerMessages": 5,\n'
            '  "sessions": 4\n'
            '}'
        )
        result = metrics_csv(payload)
        self.assertEqual(result, f"{EXPECTED_HEADER}\n3,4,10,5,2\n")
        self.assertTrue(result.endswith("\n"))
        self.assertNotIn("\r", result)
        self.assertEqual(result.count("\n"), 2)
        lines = result.splitlines()
        self.assertEqual(len(lines), 2)
        self.assertEqual(lines[0], EXPECTED_HEADER)
        self.assertEqual(lines[1], "3,4,10,5,2")

    def test_zero_values(self) -> None:
        payload = (
            '{"members": 0, "sessions": 0, "messages": 0, '
            '"peerMessages": 0, "pending": 0}'
        )
        result = metrics_csv(payload)
        self.assertEqual(result, f"{EXPECTED_HEADER}\n0,0,0,0,0\n")
        self.assertEqual(result.count("\n"), 2)
        self.assertEqual(len(result.splitlines()), 2)

    def test_boundary_equal_to_messages(self) -> None:
        payload = (
            '{"pending": 7, "peerMessages": 7, "messages": 7, '
            '"sessions": 2, "members": 1}'
        )
        result = metrics_csv(payload)
        self.assertEqual(result, f"{EXPECTED_HEADER}\n1,2,7,7,7\n")

    def test_bad_json_raises_value_error(self) -> None:
        invalid_payloads = [
            "",
            "   \n\t  ",
            '{"members": 1',
            '{"members": 1, "sessions": 1, "messages": 1, "peerMessages": 0, "pending": 0,}',
            "not json",
            "[]",
            "123",
            "null",
            '"members"',
            "true",
        ]
        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    metrics_csv(payload)

    def test_missing_keys_raises_value_error(self) -> None:
        invalid_payloads = [
            "{}",
            '{"sessions": 1, "messages": 2, "peerMessages": 1, "pending": 0}',
            '{"members": 1, "messages": 2, "peerMessages": 1, "pending": 0}',
            '{"members": 1, "sessions": 1, "peerMessages": 0, "pending": 0}',
            '{"members": 1, "sessions": 1, "messages": 2, "pending": 0}',
            '{"members": 1, "sessions": 1, "messages": 2, "peerMessages": 1}',
        ]
        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    metrics_csv(payload)

    def test_extra_keys_raises_value_error(self) -> None:
        invalid_payloads = [
            '{"members": 1, "sessions": 1, "messages": 2, "peerMessages": 1, "pending": 0, "extra": 0}',
            '{"members": 1, "sessions": 1, "messages": 2, "peerMessages": 1, "pending": 0, "unknown": "x"}',
        ]
        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    metrics_csv(payload)

    def test_duplicate_keys_raises_value_error(self) -> None:
        invalid_payloads = [
            '{"members": 1, "members": 2, "sessions": 1, "messages": 2, "peerMessages": 1, "pending": 0}',
            '{"members": 1, "sessions": 1, "messages": 2, "peerMessages": 1, "pending": 0, "pending": 0}',
        ]
        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    metrics_csv(payload)

    def test_boolean_values_raises_value_error(self) -> None:
        invalid_payloads = [
            '{"members": true, "sessions": 1, "messages": 2, "peerMessages": 1, "pending": 0}',
            '{"members": 1, "sessions": false, "messages": 2, "peerMessages": 1, "pending": 0}',
            '{"members": 1, "sessions": 1, "messages": true, "peerMessages": 0, "pending": 0}',
            '{"members": 1, "sessions": 1, "messages": 2, "peerMessages": true, "pending": 0}',
            '{"members": 1, "sessions": 1, "messages": 2, "peerMessages": 1, "pending": false}',
        ]
        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    metrics_csv(payload)

    def test_negative_values_raises_value_error(self) -> None:
        invalid_payloads = [
            '{"members": -1, "sessions": 1, "messages": 2, "peerMessages": 1, "pending": 0}',
            '{"members": 1, "sessions": -1, "messages": 2, "peerMessages": 1, "pending": 0}',
            '{"members": 1, "sessions": 1, "messages": -1, "peerMessages": 0, "pending": 0}',
            '{"members": 1, "sessions": 1, "messages": 2, "peerMessages": -1, "pending": 0}',
            '{"members": 1, "sessions": 1, "messages": 2, "peerMessages": 1, "pending": -1}',
        ]
        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    metrics_csv(payload)

    def test_float_and_non_finite_values_raises_value_error(self) -> None:
        invalid_payloads = [
            '{"members": 1.5, "sessions": 1, "messages": 2, "peerMessages": 1, "pending": 0}',
            '{"members": 1, "sessions": 1.0, "messages": 2, "peerMessages": 1, "pending": 0}',
            '{"members": 1, "sessions": 1, "messages": 1e2, "peerMessages": 1, "pending": 0}',
            '{"members": 1, "sessions": 1, "messages": 2, "peerMessages": 0.0, "pending": 0}',
            '{"members": NaN, "sessions": 1, "messages": 2, "peerMessages": 1, "pending": 0}',
            '{"members": Infinity, "sessions": 1, "messages": 2, "peerMessages": 1, "pending": 0}',
            '{"members": -Infinity, "sessions": 1, "messages": 2, "peerMessages": 1, "pending": 0}',
        ]
        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    metrics_csv(payload)

    def test_counts_exceeding_messages_raises_value_error(self) -> None:
        invalid_payloads = [
            '{"members": 1, "sessions": 1, "messages": 3, "peerMessages": 4, "pending": 0}',
            '{"members": 1, "sessions": 1, "messages": 3, "peerMessages": 0, "pending": 4}',
            '{"members": 1, "sessions": 1, "messages": 3, "peerMessages": 5, "pending": 6}',
            '{"members": 0, "sessions": 0, "messages": 0, "peerMessages": 1, "pending": 0}',
            '{"members": 0, "sessions": 0, "messages": 0, "peerMessages": 0, "pending": 1}',
        ]
        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    metrics_csv(payload)

    def test_non_integer_values_and_non_string_inputs_raises_value_error(self) -> None:
        invalid_payloads = [
            '{"members": "1", "sessions": 1, "messages": 2, "peerMessages": 1, "pending": 0}',
            '{"members": null, "sessions": 1, "messages": 2, "peerMessages": 1, "pending": 0}',
            '{"members": [1], "sessions": 1, "messages": 2, "peerMessages": 1, "pending": 0}',
            '{"members": {}, "sessions": 1, "messages": 2, "peerMessages": 1, "pending": 0}',
        ]
        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    metrics_csv(payload)

        for non_str in (None, 123, {}, []):
            with self.subTest(non_str=non_str):
                with self.assertRaises(ValueError):
                    metrics_csv(non_str)  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
