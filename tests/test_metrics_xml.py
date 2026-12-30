"""Unit tests for tools.metrics_xml.metrics_xml."""

from __future__ import annotations

import json
import unittest
from unittest import mock
import xml.etree.ElementTree as ET

from tools import validate_metrics
from tools.metrics_xml import metrics_xml

EXPECTED_ORDER = ("members", "sessions", "messages", "peerMessages", "pending")


class TestMetricsXml(unittest.TestCase):
    """Tests for converting validated metrics JSON to single-line XML."""

    def test_unordered_input_returns_exact_single_line_xml(self) -> None:
        raw = (
            '{\n'
            '  "pending": 2,\n'
            '  "peerMessages": 3,\n'
            '  "messages": 10,\n'
            '  "sessions": 4,\n'
            '  "members": 5\n'
            '}\n'
        )
        expected = (
            "<metrics>"
            "<members>5</members>"
            "<sessions>4</sessions>"
            "<messages>10</messages>"
            "<peerMessages>3</peerMessages>"
            "<pending>2</pending>"
            "</metrics>"
        )

        result = metrics_xml(raw)

        self.assertEqual(result, expected)
        self.assertNotIn("\n", result)
        self.assertNotIn("\r", result)

        root = ET.fromstring(result)
        self.assertEqual(root.tag, "metrics")
        self.assertEqual(tuple(child.tag for child in root), EXPECTED_ORDER)
        self.assertEqual(
            [child.text for child in root],
            ["5", "4", "10", "3", "2"],
        )

    def test_zero_values(self) -> None:
        raw = json.dumps(
            {
                "pending": 0,
                "messages": 0,
                "sessions": 0,
                "peerMessages": 0,
                "members": 0,
            }
        )
        expected = (
            "<metrics>"
            "<members>0</members>"
            "<sessions>0</sessions>"
            "<messages>0</messages>"
            "<peerMessages>0</peerMessages>"
            "<pending>0</pending>"
            "</metrics>"
        )

        result = metrics_xml(raw)

        self.assertEqual(result, expected)
        self.assertNotIn("\n", result)
        self.assertNotIn("\r", result)

    def test_boundary_equal_message_counts_and_large_integers(self) -> None:
        raw = (
            '{"peerMessages": 1000000000000, "pending": 1000000000000, '
            '"messages": 1000000000000, "members": 42, "sessions": 99}'
        )
        expected = (
            "<metrics>"
            "<members>42</members>"
            "<sessions>99</sessions>"
            "<messages>1000000000000</messages>"
            "<peerMessages>1000000000000</peerMessages>"
            "<pending>1000000000000</pending>"
            "</metrics>"
        )

        result = metrics_xml(raw)

        self.assertEqual(result, expected)
        self.assertNotIn("\n", result)

    def test_delegates_validation_to_validate_metrics(self) -> None:
        raw = '{"members": 1, "sessions": 2, "messages": 3, "peerMessages": 1, "pending": 2}'
        with mock.patch.object(
            validate_metrics,
            "validate",
            wraps=validate_metrics.validate,
        ) as spy:
            result = metrics_xml(raw)

        spy.assert_called_once_with(raw)
        self.assertEqual(
            result,
            "<metrics><members>1</members><sessions>2</sessions>"
            "<messages>3</messages><peerMessages>1</peerMessages>"
            "<pending>2</pending></metrics>",
        )

    def test_duplicate_keys_raise_value_error(self) -> None:
        cases = [
            '{"members": 1, "members": 2, "sessions": 1, "messages": 3, "peerMessages": 1, "pending": 1}',
            '{"members": 1, "members": 1, "sessions": 1, "messages": 3, "peerMessages": 1, "pending": 1}',
            '{"members": 1, "sessions": 1, "messages": 3, "peerMessages": 1, "pending": 1, "pending": 0}',
        ]
        for raw in cases:
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError):
                    metrics_xml(raw)

    def test_non_string_and_invalid_json_raise_value_error(self) -> None:
        invalid_inputs: list[object] = [
            None,
            123,
            3.14,
            True,
            [],
            {
                "members": 1,
                "sessions": 1,
                "messages": 1,
                "peerMessages": 0,
                "pending": 0,
            },
            b'{"members": 0, "sessions": 0, "messages": 0, "peerMessages": 0, "pending": 0}',
            "",
            "   ",
            "{",
            "not json",
            "[]",
            "123",
            "null",
            '"metrics"',
            '{"members": 0, "sessions": 0, "messages": 0, "peerMessages": 0, "pending": 0} trailing',
        ]
        for bad_input in invalid_inputs:
            with self.subTest(bad_input=bad_input):
                with self.assertRaises(ValueError):
                    metrics_xml(bad_input)  # type: ignore[arg-type]

    def test_missing_extra_or_misnamed_fields_raise_value_error(self) -> None:
        base = {
            "members": 1,
            "sessions": 2,
            "messages": 5,
            "peerMessages": 2,
            "pending": 1,
        }
        cases: list[tuple[str, str]] = [("empty_object", "{}")]

        for field in EXPECTED_ORDER:
            missing = dict(base)
            del missing[field]
            cases.append((f"missing_{field}", json.dumps(missing)))

        extra = dict(base)
        extra["extra"] = 0
        cases.append(("extra_field", json.dumps(extra)))

        wrong_case = dict(base)
        del wrong_case["peerMessages"]
        wrong_case["peermessages"] = 2
        cases.append(("wrong_case_field", json.dumps(wrong_case)))

        for label, raw in cases:
            with self.subTest(case=label):
                with self.assertRaises(ValueError):
                    metrics_xml(raw)

    def test_invalid_field_value_types_and_constants_raise_value_error(self) -> None:
        cases = [
            ("bool_true", '{"members": true, "sessions": 1, "messages": 2, "peerMessages": 1, "pending": 1}'),
            ("bool_false", '{"members": 1, "sessions": false, "messages": 2, "peerMessages": 1, "pending": 1}'),
            ("float_dot_zero", '{"members": 1.0, "sessions": 1, "messages": 2, "peerMessages": 1, "pending": 1}'),
            ("float_fraction", '{"members": 1, "sessions": 1.5, "messages": 2, "peerMessages": 1, "pending": 1}'),
            ("float_scientific", '{"members": 1, "sessions": 1, "messages": 1e2, "peerMessages": 1, "pending": 1}'),
            ("string_number", '{"members": "1", "sessions": 1, "messages": 2, "peerMessages": 1, "pending": 1}'),
            ("null_value", '{"members": 1, "sessions": null, "messages": 2, "peerMessages": 1, "pending": 1}'),
            ("list_value", '{"members": [1], "sessions": 1, "messages": 2, "peerMessages": 1, "pending": 1}'),
            ("object_value", '{"members": {}, "sessions": 1, "messages": 2, "peerMessages": 1, "pending": 1}'),
            ("nan_constant", '{"members": NaN, "sessions": 1, "messages": 2, "peerMessages": 1, "pending": 1}'),
            ("infinity_constant", '{"members": Infinity, "sessions": 1, "messages": 2, "peerMessages": 1, "pending": 1}'),
            ("neg_infinity_constant", '{"members": -Infinity, "sessions": 1, "messages": 2, "peerMessages": 1, "pending": 1}'),
        ]
        for label, raw in cases:
            with self.subTest(case=label):
                with self.assertRaises(ValueError):
                    metrics_xml(raw)

    def test_negative_counts_raise_value_error(self) -> None:
        base = {
            "members": 1,
            "sessions": 1,
            "messages": 2,
            "peerMessages": 1,
            "pending": 1,
        }
        for field in EXPECTED_ORDER:
            payload = dict(base)
            payload[field] = -1
            with self.subTest(field=field):
                with self.assertRaises(ValueError):
                    metrics_xml(json.dumps(payload))

    def test_count_constraints_raise_value_error(self) -> None:
        cases = [
            (
                "peerMessages_exceeds_messages",
                {"members": 1, "sessions": 1, "messages": 2, "peerMessages": 3, "pending": 0},
            ),
            (
                "pending_exceeds_messages",
                {"members": 1, "sessions": 1, "messages": 2, "peerMessages": 0, "pending": 3},
            ),
            (
                "both_exceed_messages",
                {"members": 1, "sessions": 1, "messages": 2, "peerMessages": 3, "pending": 4},
            ),
            (
                "peerMessages_nonzero_when_messages_zero",
                {"members": 0, "sessions": 0, "messages": 0, "peerMessages": 1, "pending": 0},
            ),
            (
                "pending_nonzero_when_messages_zero",
                {"members": 0, "sessions": 0, "messages": 0, "peerMessages": 0, "pending": 1},
            ),
        ]
        for label, payload in cases:
            with self.subTest(case=label):
                with self.assertRaises(ValueError):
                    metrics_xml(json.dumps(payload))


if __name__ == "__main__":
    unittest.main()
