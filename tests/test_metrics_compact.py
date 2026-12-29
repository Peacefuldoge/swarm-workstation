"""Unit tests for tools.metrics_compact."""

from __future__ import annotations

import unittest

from tools.metrics_compact import metrics_compact


class MetricsCompactTests(unittest.TestCase):
    def test_unordered_keys_returns_fixed_order_tuple(self) -> None:
        text = (
            '{"pending": 2, "messages": 10, "members": 3,'
            ' "peerMessages": 7, "sessions": 4}'
        )
        result = metrics_compact(text)
        self.assertIs(type(result), tuple)
        self.assertEqual(result, (3, 4, 10, 7, 2))
        self.assertEqual(len(result), 5)
        for value in result:
            self.assertIs(type(value), int)

    def test_boundary_equal_to_messages(self) -> None:
        text = (
            '{"peerMessages": 5, "pending": 5, "sessions": 2,'
            ' "members": 1, "messages": 5}'
        )
        self.assertEqual(metrics_compact(text), (1, 2, 5, 5, 5))

    def test_all_zeros(self) -> None:
        text = (
            '{"sessions": 0, "pending": 0, "members": 0,'
            ' "messages": 0, "peerMessages": 0}'
        )
        result = metrics_compact(text)
        self.assertIs(type(result), tuple)
        self.assertEqual(result, (0, 0, 0, 0, 0))
        for value in result:
            self.assertIs(type(value), int)

    def test_duplicate_keys_raise_value_error(self) -> None:
        cases = [
            (
                "duplicate_different_value",
                '{"members": 1, "members": 2, "sessions": 1,'
                ' "messages": 5, "peerMessages": 2, "pending": 1}',
            ),
            (
                "duplicate_same_value",
                '{"members": 1, "sessions": 1, "messages": 5,'
                ' "peerMessages": 2, "pending": 1, "pending": 1}',
            ),
        ]
        for label, payload in cases:
            with self.subTest(case=label):
                with self.assertRaises(ValueError):
                    metrics_compact(payload)

    def test_boolean_values_raise_value_error(self) -> None:
        cases = [
            (
                "true_value",
                '{"members": true, "sessions": 1, "messages": 5,'
                ' "peerMessages": 2, "pending": 1}',
            ),
            (
                "false_value",
                '{"members": 1, "sessions": false, "messages": 0,'
                ' "peerMessages": 0, "pending": 0}',
            ),
            (
                "bool_in_messages",
                '{"members": 1, "sessions": 1, "messages": true,'
                ' "peerMessages": 0, "pending": 0}',
            ),
        ]
        for label, payload in cases:
            with self.subTest(case=label):
                with self.assertRaises(ValueError):
                    metrics_compact(payload)

    def test_out_of_bounds_counts_raise_value_error(self) -> None:
        cases = [
            (
                "peer_messages_exceeds_messages",
                '{"members": 1, "sessions": 1, "messages": 3,'
                ' "peerMessages": 4, "pending": 1}',
            ),
            (
                "pending_exceeds_messages",
                '{"members": 1, "sessions": 1, "messages": 3,'
                ' "peerMessages": 1, "pending": 4}',
            ),
            (
                "negative_members",
                '{"members": -1, "sessions": 1, "messages": 3,'
                ' "peerMessages": 1, "pending": 1}',
            ),
            (
                "negative_messages",
                '{"members": 1, "sessions": 1, "messages": -1,'
                ' "peerMessages": 0, "pending": 0}',
            ),
            (
                "negative_pending",
                '{"members": 1, "sessions": 1, "messages": 3,'
                ' "peerMessages": 1, "pending": -1}',
            ),
        ]
        for label, payload in cases:
            with self.subTest(case=label):
                with self.assertRaises(ValueError):
                    metrics_compact(payload)

    def test_other_invalid_inputs_raise_value_error(self) -> None:
        cases: list[tuple[str, object]] = [
            ("empty_string", ""),
            ("malformed_json", '{"members": 1'),
            ("json_list", "[1, 2, 3, 4, 5]"),
            ("json_null", "null"),
            ("json_scalar", "42"),
            (
                "missing_field",
                '{"members": 1, "sessions": 1, "messages": 2, "peerMessages": 1}',
            ),
            (
                "extra_field",
                '{"members": 1, "sessions": 1, "messages": 2,'
                ' "peerMessages": 1, "pending": 1, "extra": 0}',
            ),
            (
                "float_value",
                '{"members": 1.0, "sessions": 1, "messages": 2,'
                ' "peerMessages": 1, "pending": 1}',
            ),
            (
                "string_value",
                '{"members": "1", "sessions": 1, "messages": 2,'
                ' "peerMessages": 1, "pending": 1}',
            ),
            (
                "null_value",
                '{"members": null, "sessions": 1, "messages": 2,'
                ' "peerMessages": 1, "pending": 1}',
            ),
            (
                "nan_constant",
                '{"members": NaN, "sessions": 1, "messages": 2,'
                ' "peerMessages": 1, "pending": 1}',
            ),
            (
                "infinity_constant",
                '{"members": Infinity, "sessions": 1, "messages": 2,'
                ' "peerMessages": 1, "pending": 1}',
            ),
            ("non_string_none", None),
            (
                "non_string_dict",
                {
                    "members": 0,
                    "sessions": 0,
                    "messages": 0,
                    "peerMessages": 0,
                    "pending": 0,
                },
            ),
        ]
        for label, payload in cases:
            with self.subTest(case=label):
                with self.assertRaises(ValueError):
                    metrics_compact(payload)  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
