"""Independent tests for metrics formatting and its command-line entry point."""

import io
import json
import sys
import unittest
from unittest.mock import patch

from tools import format_metrics as formatter
from tools.validate_metrics import validate


METRICS = {
    "members": 3,
    "sessions": 7,
    "messages": 42,
    "peerMessages": 19,
    "pending": 5,
}

EXPECTED = (
    "members: 3\n"
    "sessions: 7\n"
    "messages: 42\n"
    "peerMessages: 19\n"
    "pending: 5"
)


class FormatMetricsTests(unittest.TestCase):
    def test_exact_output(self):
        result = formatter.format_metrics(json.dumps(METRICS))
        self.assertEqual(result, EXPECTED)
        self.assertEqual(len(result.splitlines()), 5)
        self.assertFalse(result.endswith("\n"))

    def test_reordered_fields_and_whitespace(self):
        text = (
            '  \n{\n  "pending": 5, "messages": 42,\n'
            '  "sessions": 7, "peerMessages": 19, "members": 3\n}\t'
        )
        self.assertEqual(formatter.format_metrics(text), EXPECTED)

    def test_all_zero(self):
        text = json.dumps(dict.fromkeys(METRICS, 0))
        self.assertEqual(
            formatter.format_metrics(text),
            "members: 0\nsessions: 0\nmessages: 0\npeerMessages: 0\npending: 0",
        )

    def test_large_integers_and_equal_message_limits(self):
        text = json.dumps({
            "members": 9007199254740993,
            "sessions": 18446744073709551617,
            "messages": 123456789012345678901234567890,
            "peerMessages": 123456789012345678901234567890,
            "pending": 123456789012345678901234567890,
        })
        self.assertEqual(
            formatter.format_metrics(text),
            "members: 9007199254740993\n"
            "sessions: 18446744073709551617\n"
            "messages: 123456789012345678901234567890\n"
            "peerMessages: 123456789012345678901234567890\n"
            "pending: 123456789012345678901234567890",
        )

    def test_shared_validator_receives_original_input(self):
        self.assertIs(formatter.validate, validate)
        valid = json.dumps(METRICS, indent=2)
        invalid = '{"members": 1, "members": 2}'
        for text in (valid, invalid):
            with self.subTest(text=text):
                with patch.object(formatter, "validate", return_value=False) as check:
                    with self.assertRaises(ValueError):
                        formatter.format_metrics(text)
                    check.assert_called_with(text)

    def test_malformed_json(self):
        valid = json.dumps(METRICS)
        for text in (
            "", " \t\n", "{", "not JSON", "{'members': 3}",
            valid[:-1], valid[:-1] + ",}", valid + " garbage", valid + valid,
            valid.replace('"members": 3', '"members": 03'),
            '{"members": "\\uZZZZ"}',
        ):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    formatter.format_metrics(text)

    def test_excessive_nesting(self):
        depth = sys.getrecursionlimit() + 100
        nested = "[" * depth + "0" + "]" * depth
        for text in (nested, '{"members":' + nested + '}', "[" * depth):
            with self.subTest(length=len(text)):
                with self.assertRaises(ValueError):
                    formatter.format_metrics(text)

    def test_non_object_json(self):
        for value in (None, True, False, 0, 1.5, "metrics", [], [METRICS]):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    formatter.format_metrics(json.dumps(value))

    def test_non_string_input(self):
        encoded = json.dumps(METRICS).encode("utf-8")
        for value in (None, True, 42, 1.5, METRICS, [], encoded, bytearray(encoded)):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    formatter.format_metrics(value)

    def test_missing_fields(self):
        for field in METRICS:
            data = METRICS.copy()
            del data[field]
            with self.subTest(field=field):
                with self.assertRaises(ValueError):
                    formatter.format_metrics(json.dumps(data))

    def test_extra_and_misspelled_fields(self):
        renamed = METRICS.copy()
        renamed["peermessages"] = renamed.pop("peerMessages")
        for data in ({}, {**METRICS, "extra": 0}, renamed):
            with self.subTest(data=data):
                with self.assertRaises(ValueError):
                    formatter.format_metrics(json.dumps(data))

    def test_duplicate_keys(self):
        original = json.dumps(METRICS)
        for field, value in METRICS.items():
            for duplicate in (value, 0):
                text = original[:-1] + f', "{field}": {duplicate}' + '}'
                with self.subTest(field=field, duplicate=duplicate):
                    with self.assertRaises(ValueError):
                        formatter.format_metrics(text)
        escaped = original[:-1] + ', "\\u006dembers": 3}'
        with self.assertRaises(ValueError):
            formatter.format_metrics(escaped)

    def test_invalid_field_values(self):
        for field in METRICS:
            for value in (-1, True, False, 1.0, 0.5, "1", None, [], {}):
                with self.subTest(field=field, value=value):
                    text = json.dumps({**METRICS, field: value})
                    with self.assertRaises(ValueError):
                        formatter.format_metrics(text)

    def test_non_integer_numeric_literals(self):
        original = json.dumps(METRICS)
        for literal in ("NaN", "Infinity", "-Infinity", "3e0", "3.0", "1e999"):
            text = original.replace('"members": 3', '"members": ' + literal)
            with self.subTest(literal=literal):
                with self.assertRaises(ValueError):
                    formatter.format_metrics(text)

    def test_message_limits(self):
        for field in ("peerMessages", "pending"):
            for messages in (0, 42):
                data = {**METRICS, "messages": messages, "peerMessages": 0, "pending": 0}
                data[field] = messages + 1
                with self.subTest(field=field, messages=messages):
                    with self.assertRaises(ValueError):
                        formatter.format_metrics(json.dumps(data))


class FormatMetricsCliTests(unittest.TestCase):
    def run_main(self, stdin):
        stdout = io.StringIO()
        stderr = io.StringIO()
        with (
            patch.object(sys, "stdin", stdin),
            patch.object(sys, "stdout", stdout),
            patch.object(sys, "stderr", stderr),
        ):
            status = formatter.main()
        return status, stdout.getvalue(), stderr.getvalue()

    def test_success(self):
        stdin = io.StringIO(json.dumps(METRICS, indent=2) + "\n")
        self.assertEqual(self.run_main(stdin), (0, EXPECTED + "\n", ""))

    def test_invalid_input(self):
        valid = json.dumps(METRICS)
        for text in (
            "", "{", "null", "{}", valid + "\n{}",
            valid[:-1] + ', "members": 3}',
            json.dumps({**METRICS, "pending": 43}),
            json.dumps({**METRICS, "members": False}),
            "[" * (sys.getrecursionlimit() + 100),
        ):
            with self.subTest(text=text[:100]):
                self.assertEqual(self.run_main(io.StringIO(text)), (1, "INVALID\n", ""))

    def test_stdin_read_errors(self):
        for error in (OSError("read failed"), UnicodeError("decode failed")):
            with self.subTest(error=type(error).__name__):
                stdin = io.StringIO()
                with patch.object(stdin, "read", side_effect=error):
                    self.assertEqual(self.run_main(stdin), (1, "INVALID\n", ""))


if __name__ == "__main__":
    unittest.main()
