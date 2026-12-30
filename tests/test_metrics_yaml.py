"""Unit tests for tools.metrics_yaml."""

from __future__ import annotations

import json
import re
import unittest
from typing import Any

from tools.metrics_yaml import metrics_yaml

EXPECTED_ORDER: tuple[str, ...] = (
    "members",
    "sessions",
    "messages",
    "peerMessages",
    "pending",
)
LINE_PATTERN = re.compile(r"^([A-Za-z]+): (0|[1-9][0-9]*)$")


def _base_metrics(**overrides: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "members": 3,
        "sessions": 2,
        "messages": 10,
        "peerMessages": 4,
        "pending": 1,
    }
    data.update(overrides)
    return data


def _parse_strict_yaml(output: str) -> tuple[tuple[str, ...], dict[str, int]]:
    if "\r" in output:
        raise AssertionError(f"Unexpected CR character in output: {output!r}")
    if not output.endswith("\n"):
        raise AssertionError(f"Output must end with LF: {output!r}")
    if output.endswith("\n\n"):
        raise AssertionError(f"Output must not have trailing blank line: {output!r}")

    lines = output.split("\n")[:-1]
    keys: list[str] = []
    parsed: dict[str, int] = {}
    for line in lines:
        match = LINE_PATTERN.fullmatch(line)
        if match is None:
            raise AssertionError(
                f"Line does not match strict '<key>: <int>' format: {line!r}"
            )
        key, raw_value = match.groups()
        value = int(raw_value, 10)
        if str(value) != raw_value:
            raise AssertionError(
                f"Value is not canonical base-10 integer: {raw_value!r}"
            )
        keys.append(key)
        parsed[key] = value
    return tuple(keys), parsed


class MetricsYamlTests(unittest.TestCase):
    def test_valid_exact_format_and_fixed_order(self) -> None:
        payload = json.dumps(_base_metrics())
        result = metrics_yaml(payload)
        expected = (
            "members: 3\n"
            "sessions: 2\n"
            "messages: 10\n"
            "peerMessages: 4\n"
            "pending: 1\n"
        )
        self.assertEqual(result, expected)

    def test_shuffled_key_order_and_json_whitespace_preserve_fixed_order(self) -> None:
        expected = (
            "members: 5\n"
            "sessions: 4\n"
            "messages: 12\n"
            "peerMessages: 7\n"
            "pending: 3\n"
        )
        variants = [
            (
                "reversed_compact",
                '{"pending":3,"peerMessages":7,"messages":12,"sessions":4,"members":5}',
            ),
            (
                "shuffled_multiline_spaces",
                (
                    "  \n\t{\n"
                    '    "messages" : 12 ,\n'
                    '    "members"  : 5 ,\n'
                    '    "pending"  : 3 ,\n'
                    '    "sessions" : 4 ,\n'
                    '    "peerMessages" : 7\n'
                    "  }\t\n  "
                ),
            ),
            (
                "shuffled_input_with_crlf",
                (
                    "{\r\n"
                    '  "sessions": 4,\r\n'
                    '  "pending": 3,\r\n'
                    '  "members": 5,\r\n'
                    '  "peerMessages": 7,\r\n'
                    '  "messages": 12\r\n'
                    "}\r\n"
                ),
            ),
        ]
        for name, raw in variants:
            with self.subTest(case=name):
                result = metrics_yaml(raw)
                self.assertEqual(result, expected)
                self.assertNotIn("\r", result)

    def test_valid_boundary_values(self) -> None:
        cases: list[tuple[str, dict[str, int]]] = [
            (
                "all_zeros",
                {
                    "members": 0,
                    "sessions": 0,
                    "messages": 0,
                    "peerMessages": 0,
                    "pending": 0,
                },
            ),
            (
                "peer_and_pending_equal_messages",
                {
                    "members": 1,
                    "sessions": 1,
                    "messages": 5,
                    "peerMessages": 5,
                    "pending": 5,
                },
            ),
            (
                "nonzero_members_and_sessions_with_zero_messages",
                {
                    "members": 42,
                    "sessions": 17,
                    "messages": 0,
                    "peerMessages": 0,
                    "pending": 0,
                },
            ),
            (
                "large_integers",
                {
                    "members": 10**18,
                    "sessions": 9_876_543_210_987_654_321,
                    "messages": 10**30,
                    "peerMessages": 10**30 - 1,
                    "pending": 10**30,
                },
            ),
        ]
        for name, values in cases:
            with self.subTest(case=name):
                result = metrics_yaml(json.dumps(values))
                expected = "".join(f"{key}: {values[key]}\n" for key in EXPECTED_ORDER)
                self.assertEqual(result, expected)
                keys, parsed = _parse_strict_yaml(result)
                self.assertEqual(keys, EXPECTED_ORDER)
                self.assertEqual(parsed, values)

    def test_output_format_strictness_and_parseability(self) -> None:
        values = {
            "members": 12,
            "sessions": 0,
            "messages": 1000,
            "peerMessages": 999,
            "pending": 0,
        }
        result = metrics_yaml(json.dumps(values))

        self.assertIsInstance(result, str)
        self.assertNotIn("\r\n", result)
        self.assertNotIn("\r", result)
        self.assertTrue(result.endswith("\n"))
        self.assertFalse(result.endswith("\n\n"))

        lines_with_endings = result.splitlines(keepends=True)
        self.assertEqual(len(lines_with_endings), len(EXPECTED_ORDER))
        for line_with_ending in lines_with_endings:
            self.assertTrue(line_with_ending.endswith("\n"))
            self.assertFalse(line_with_ending.endswith("\r\n"))
            body = line_with_ending[:-1]
            self.assertEqual(body, body.strip())
            self.assertEqual(body.count(":"), 1)
            self.assertEqual(body.count(" "), 1)

        keys, parsed = _parse_strict_yaml(result)
        self.assertEqual(keys, EXPECTED_ORDER)
        self.assertEqual(parsed, values)
        for key in EXPECTED_ORDER:
            self.assertIs(type(parsed[key]), int)

    def test_malformed_json_raises_value_error(self) -> None:
        malformed_inputs = [
            "",
            "   \n\t  ",
            "not json",
            '{"members": 1, "sessions": 1',
            '{"members": 1, "sessions": 1, "messages": 1, "peerMessages": 0, "pending": 0,}',
            "{'members': 1, 'sessions': 1, 'messages': 1, 'peerMessages': 0, 'pending': 0}",
            '{"members": 1, "sessions": 1, "messages": 1, "peerMessages": 0, "pending": 0} trailing',
            "[]",
            "123",
            '"metrics"',
            "true",
            "false",
            "null",
        ]
        for raw in malformed_inputs:
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError):
                    metrics_yaml(raw)

    def test_non_string_inputs_raise_value_error(self) -> None:
        non_strings: list[Any] = [
            None,
            0,
            123,
            3.14,
            True,
            False,
            b'{"members": 1, "sessions": 1, "messages": 1, "peerMessages": 0, "pending": 0}',
            _base_metrics(),
            list(EXPECTED_ORDER),
        ]
        for bad_input in non_strings:
            with self.subTest(input_type=type(bad_input).__name__, value=bad_input):
                with self.assertRaises(ValueError):
                    metrics_yaml(bad_input)  # type: ignore[arg-type]

    def test_missing_fields_raise_value_error(self) -> None:
        with self.subTest(missing="all"):
            with self.assertRaises(ValueError):
                metrics_yaml("{}")

        for field in EXPECTED_ORDER:
            data = _base_metrics()
            del data[field]
            with self.subTest(missing=field):
                with self.assertRaises(ValueError):
                    metrics_yaml(json.dumps(data))

    def test_extra_or_renamed_fields_raise_value_error(self) -> None:
        with_extra = _base_metrics(extra=0)
        with self.subTest(case="extra_field"):
            with self.assertRaises(ValueError):
                metrics_yaml(json.dumps(with_extra))

        wrong_case = _base_metrics()
        wrong_case["peermessages"] = wrong_case.pop("peerMessages")
        with self.subTest(case="wrong_case_field"):
            with self.assertRaises(ValueError):
                metrics_yaml(json.dumps(wrong_case))

    def test_duplicate_keys_raise_value_error(self) -> None:
        duplicate_cases = [
            (
                "duplicate_different_value",
                '{"members": 1, "members": 2, "sessions": 1, "messages": 5, "peerMessages": 1, "pending": 0}',
            ),
            (
                "duplicate_same_value",
                '{"members": 1, "sessions": 1, "messages": 5, "peerMessages": 1, "pending": 0, "pending": 0}',
            ),
            (
                "duplicate_middle_key",
                '{"members": 1, "sessions": 1, "messages": 5, "messages": 5, "peerMessages": 1, "pending": 0}',
            ),
        ]
        for name, raw in duplicate_cases:
            with self.subTest(case=name):
                with self.assertRaises(ValueError):
                    metrics_yaml(raw)

    def test_negative_values_raise_value_error(self) -> None:
        for field in EXPECTED_ORDER:
            for bad_value in (-1, -100):
                data = _base_metrics(**{field: bad_value})
                with self.subTest(field=field, value=bad_value):
                    with self.assertRaises(ValueError):
                        metrics_yaml(json.dumps(data))

    def test_boolean_values_raise_value_error(self) -> None:
        for field in EXPECTED_ORDER:
            for bad_value in (True, False):
                data = _base_metrics(**{field: bad_value})
                with self.subTest(field=field, value=bad_value):
                    with self.assertRaises(ValueError):
                        metrics_yaml(json.dumps(data))

    def test_float_values_raise_value_error(self) -> None:
        base = _base_metrics()
        float_literals = ("1.5", "1.0", "0.0", "-0.0", "1e2", "1e0", "1e-1")
        for field in EXPECTED_ORDER:
            for literal in float_literals:
                parts = [
                    f'"{key}": {literal if key == field else base[key]}'
                    for key in EXPECTED_ORDER
                ]
                raw = "{" + ", ".join(parts) + "}"
                with self.subTest(field=field, literal=literal):
                    with self.assertRaises(ValueError):
                        metrics_yaml(raw)

    def test_null_and_other_non_integer_values_raise_value_error(self) -> None:
        for field in EXPECTED_ORDER:
            for bad_value in (None, "1", [], {}):
                data = _base_metrics(**{field: bad_value})
                with self.subTest(field=field, value=bad_value):
                    with self.assertRaises(ValueError):
                        metrics_yaml(json.dumps(data))

    def test_nan_and_infinity_raise_value_error(self) -> None:
        base = _base_metrics()
        constants = ("NaN", "Infinity", "-Infinity")
        for field in EXPECTED_ORDER:
            for const in constants:
                parts = [
                    f'"{key}": {const if key == field else base[key]}'
                    for key in EXPECTED_ORDER
                ]
                raw = "{" + ", ".join(parts) + "}"
                with self.subTest(field=field, constant=const):
                    with self.assertRaises(ValueError):
                        metrics_yaml(raw)

    def test_peer_messages_greater_than_messages_raises_value_error(self) -> None:
        cases = [
            _base_metrics(messages=0, peerMessages=1, pending=0),
            _base_metrics(messages=5, peerMessages=6, pending=0),
            _base_metrics(messages=10**18, peerMessages=10**18 + 1, pending=0),
        ]
        for data in cases:
            with self.subTest(
                messages=data["messages"], peerMessages=data["peerMessages"]
            ):
                with self.assertRaises(ValueError):
                    metrics_yaml(json.dumps(data))

    def test_pending_greater_than_messages_raises_value_error(self) -> None:
        cases = [
            _base_metrics(messages=0, peerMessages=0, pending=1),
            _base_metrics(messages=5, peerMessages=0, pending=6),
            _base_metrics(messages=10**18, peerMessages=0, pending=10**18 + 1),
        ]
        for data in cases:
            with self.subTest(messages=data["messages"], pending=data["pending"]):
                with self.assertRaises(ValueError):
                    metrics_yaml(json.dumps(data))

    def test_both_peer_messages_and_pending_greater_than_messages_raises_value_error(
        self,
    ) -> None:
        data = _base_metrics(messages=3, peerMessages=4, pending=5)
        with self.assertRaises(ValueError):
            metrics_yaml(json.dumps(data))


if __name__ == "__main__":
    unittest.main()
