"""Unit tests for tools.metrics_properties.metrics_properties."""

from __future__ import annotations

import json
import random
import re
import unittest

from tools.metrics_properties import metrics_properties
from tools.validate_metrics import validate

EXPECTED_ORDER = ("members", "sessions", "messages", "peerMessages", "pending")
DECIMAL_INT_RE = re.compile(r"^(0|[1-9][0-9]*)$")


def _make_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "members": 3,
        "sessions": 5,
        "messages": 10,
        "peerMessages": 4,
        "pending": 2,
    }
    payload.update(overrides)
    return payload


class TestMetricsProperties(unittest.TestCase):
    """Comprehensive tests for exporting validated collaboration metrics."""

    def test_valid_exact_key_order_and_lf_endings(self) -> None:
        raw = (
            '{"pending": 2, "peerMessages": 4, "messages": 12, '
            '"sessions": 5, "members": 3}'
        )
        self.assertTrue(validate(raw))

        output = metrics_properties(raw)
        expected = (
            "members=3\n"
            "sessions=5\n"
            "messages=12\n"
            "peerMessages=4\n"
            "pending=2\n"
        )
        self.assertEqual(output, expected)
        self.assertNotIn("\r", output)
        self.assertTrue(output.endswith("\n"))
        self.assertEqual(output.count("\n"), len(EXPECTED_ORDER))

    def test_valid_normalized_integers_and_boundaries(self) -> None:
        cases: list[tuple[str, str, str]] = [
            (
                "all_zeros",
                json.dumps(
                    {
                        "members": 0,
                        "sessions": 0,
                        "messages": 0,
                        "peerMessages": 0,
                        "pending": 0,
                    }
                ),
                "members=0\nsessions=0\nmessages=0\npeerMessages=0\npending=0\n",
            ),
            (
                "all_ones",
                json.dumps(
                    {
                        "members": 1,
                        "sessions": 1,
                        "messages": 1,
                        "peerMessages": 1,
                        "pending": 1,
                    }
                ),
                "members=1\nsessions=1\nmessages=1\npeerMessages=1\npending=1\n",
            ),
            (
                "bounds_equal_messages",
                json.dumps(
                    {
                        "members": 0,
                        "sessions": 0,
                        "messages": 7,
                        "peerMessages": 7,
                        "pending": 7,
                    }
                ),
                "members=0\nsessions=0\nmessages=7\npeerMessages=7\npending=7\n",
            ),
            (
                "negative_zero_normalized",
                (
                    '{"members": -0, "sessions": 0, "messages": 1, '
                    '"peerMessages": -0, "pending": 1}'
                ),
                "members=0\nsessions=0\nmessages=1\npeerMessages=0\npending=1\n",
            ),
            (
                "large_integers",
                json.dumps(
                    {
                        "members": 10**24,
                        "sessions": 2**80,
                        "messages": 10**30 + 99,
                        "peerMessages": 10**30 + 99,
                        "pending": 10**30,
                    }
                ),
                (
                    f"members={10**24}\n"
                    f"sessions={2**80}\n"
                    f"messages={10**30 + 99}\n"
                    f"peerMessages={10**30 + 99}\n"
                    f"pending={10**30}\n"
                ),
            ),
        ]
        for label, raw, expected in cases:
            with self.subTest(case=label):
                self.assertTrue(validate(raw))
                self.assertEqual(metrics_properties(raw), expected)

    def test_valid_whitespace_crlf_and_unicode_escaped_keys(self) -> None:
        pretty_crlf = (
            "\r\n{\r\n"
            '  "pending": 1,\r\n'
            '  "messages": 8,\r\n'
            '  "sessions": 2,\r\n'
            '  "peerMessages": 3,\r\n'
            '  "members": 4\r\n'
            "}\r\n"
        )
        unicode_keys = (
            '{"\\u006dembers": 4, "sessions": 2, "messages": 8, '
            '"peer\\u004dessages": 3, "pending": 1}'
        )
        expected = (
            "members=4\n"
            "sessions=2\n"
            "messages=8\n"
            "peerMessages=3\n"
            "pending=1\n"
        )
        for label, raw in (
            ("pretty_crlf", pretty_crlf),
            ("unicode_keys", unicode_keys),
        ):
            with self.subTest(case=label):
                self.assertTrue(validate(raw))
                output = metrics_properties(raw)
                self.assertEqual(output, expected)
                self.assertNotIn("\r", output)

    def test_invalid_types_raise_value_error(self) -> None:
        valid_bytes = json.dumps(_make_payload()).encode("utf-8")
        invalid_inputs: list[object] = [
            None,
            0,
            42,
            3.14,
            True,
            False,
            [],
            _make_payload(),
            valid_bytes,
            bytearray(valid_bytes),
        ]
        for value in invalid_inputs:
            with self.subTest(value_type=type(value).__name__, value=value):
                self.assertFalse(validate(value))  # type: ignore[arg-type]
                with self.assertRaises(ValueError):
                    metrics_properties(value)  # type: ignore[arg-type]

    def test_missing_and_extra_fields_raise_value_error(self) -> None:
        invalid_payloads: list[tuple[str, dict[str, object]]] = [
            ("empty_object", {}),
        ]
        for field in EXPECTED_ORDER:
            missing = _make_payload()
            del missing[field]
            invalid_payloads.append((f"missing_{field}", missing))

        extra = _make_payload(extraField=1)
        invalid_payloads.append(("extra_field", extra))

        replaced = _make_payload()
        del replaced["pending"]
        replaced["queued"] = 1
        invalid_payloads.append(("replaced_field", replaced))

        wrong_case = _make_payload()
        del wrong_case["peerMessages"]
        wrong_case["peermessages"] = 1
        invalid_payloads.append(("wrong_case_field", wrong_case))

        for label, payload in invalid_payloads:
            raw = json.dumps(payload)
            with self.subTest(case=label):
                self.assertFalse(validate(raw))
                with self.assertRaises(ValueError):
                    metrics_properties(raw)

    def test_negative_values_raise_value_error(self) -> None:
        for field in EXPECTED_ORDER:
            for negative in (-1, -100, -(10**20)):
                raw = json.dumps(_make_payload(**{field: negative}))
                with self.subTest(field=field, value=negative):
                    self.assertFalse(validate(raw))
                    with self.assertRaises(ValueError):
                        metrics_properties(raw)

    def test_booleans_and_non_integer_values_raise_value_error(self) -> None:
        bad_values: list[object] = [True, False, None, "0", "1", [], {}]
        for field in EXPECTED_ORDER:
            for bad_value in bad_values:
                raw = json.dumps(_make_payload(**{field: bad_value}))
                with self.subTest(field=field, bad_value=bad_value):
                    self.assertFalse(validate(raw))
                    with self.assertRaises(ValueError):
                        metrics_properties(raw)

    def test_duplicate_keys_raise_value_error(self) -> None:
        cases = [
            (
                "duplicate_same_value",
                '{"members": 1, "members": 1, "sessions": 1, '
                '"messages": 2, "peerMessages": 1, "pending": 0}',
            ),
            (
                "duplicate_different_value",
                '{"members": 1, "sessions": 1, "messages": 2, '
                '"messages": 5, "peerMessages": 1, "pending": 0}',
            ),
            (
                "duplicate_unicode_escaped",
                '{"members": 1, "\\u006dembers": 1, "sessions": 1, '
                '"messages": 2, "peerMessages": 1, "pending": 0}',
            ),
            (
                "duplicate_masks_violation",
                '{"members": 1, "sessions": 1, "messages": 2, '
                '"peerMessages": 1, "pending": 99, "pending": 0}',
            ),
        ]
        for label, raw in cases:
            with self.subTest(case=label):
                self.assertFalse(validate(raw))
                with self.assertRaises(ValueError):
                    metrics_properties(raw)

    def test_malformed_json_and_non_object_roots_raise_value_error(self) -> None:
        malformed_cases = [
            ("empty_string", ""),
            ("whitespace_only", "   \n\t  "),
            ("truncated", '{"members": 1, "sessions": 2'),
            (
                "trailing_comma",
                '{"members": 1, "sessions": 1, "messages": 1, '
                '"peerMessages": 0, "pending": 0,}',
            ),
            (
                "single_quotes",
                "{'members': 1, 'sessions': 1, 'messages': 1, "
                "'peerMessages': 0, 'pending': 0}",
            ),
            (
                "unquoted_keys",
                "{members: 1, sessions: 1, messages: 1, "
                "peerMessages: 0, pending: 0}",
            ),
            (
                "leading_zero_number",
                '{"members": 01, "sessions": 1, "messages": 1, '
                '"peerMessages": 0, "pending": 0}',
            ),
            (
                "leading_plus_number",
                '{"members": +1, "sessions": 1, "messages": 1, '
                '"peerMessages": 0, "pending": 0}',
            ),
            (
                "trailing_garbage",
                '{"members": 1, "sessions": 1, "messages": 1, '
                '"peerMessages": 0, "pending": 0} extra',
            ),
            (
                "utf8_bom_prefix",
                '\ufeff{"members": 1, "sessions": 1, "messages": 1, '
                '"peerMessages": 0, "pending": 0}',
            ),
            ("top_level_array", "[]"),
            ("top_level_int", "123"),
            ("top_level_string", '"metrics"'),
            ("top_level_null", "null"),
            ("top_level_bool", "true"),
            ("deeply_nested", "[" * 1500 + "]" * 1500),
        ]
        for label, raw in malformed_cases:
            with self.subTest(case=label):
                self.assertFalse(validate(raw))
                with self.assertRaises(ValueError):
                    metrics_properties(raw)

    def test_json_constants_and_floats_raise_value_error(self) -> None:
        raw_tokens = [
            "NaN",
            "Infinity",
            "-Infinity",
            "0.0",
            "-0.0",
            "1.0",
            "1.5",
            "1e0",
            "1e2",
            "1E5",
            "1.0e2",
            "1e-1",
        ]
        defaults = _make_payload()
        for token in raw_tokens:
            for field in ("members", "messages", "pending"):
                pairs = []
                for key in EXPECTED_ORDER:
                    rendered = token if key == field else str(defaults[key])
                    pairs.append(f'"{key}": {rendered}')
                raw = "{" + ", ".join(pairs) + "}"
                with self.subTest(field=field, token=token):
                    self.assertFalse(validate(raw))
                    with self.assertRaises(ValueError):
                        metrics_properties(raw)

        for top_constant in ("NaN", "Infinity", "-Infinity"):
            with self.subTest(top_level=top_constant):
                self.assertFalse(validate(top_constant))
                with self.assertRaises(ValueError):
                    metrics_properties(top_constant)

    def test_message_constraint_violations_raise_value_error(self) -> None:
        cases = [
            (
                "peer_exceeds_zero_messages",
                _make_payload(messages=0, peerMessages=1, pending=0),
            ),
            (
                "pending_exceeds_zero_messages",
                _make_payload(messages=0, peerMessages=0, pending=1),
            ),
            (
                "peer_exceeds_messages",
                _make_payload(messages=5, peerMessages=6, pending=2),
            ),
            (
                "pending_exceeds_messages",
                _make_payload(messages=5, peerMessages=2, pending=6),
            ),
            (
                "both_exceed_messages",
                _make_payload(messages=5, peerMessages=6, pending=7),
            ),
            (
                "large_peer_exceeds_messages",
                _make_payload(messages=10**25, peerMessages=10**25 + 1, pending=0),
            ),
            (
                "large_pending_exceeds_messages",
                _make_payload(messages=10**25, peerMessages=0, pending=10**25 + 1),
            ),
        ]
        for label, payload in cases:
            raw = json.dumps(payload)
            with self.subTest(case=label):
                self.assertFalse(validate(raw))
                with self.assertRaises(ValueError):
                    metrics_properties(raw)

    def test_property_invariants_across_valid_inputs(self) -> None:
        rng = random.Random(20261230)
        samples: list[dict[str, int]] = [
            {
                "members": 0,
                "sessions": 0,
                "messages": 0,
                "peerMessages": 0,
                "pending": 0,
            },
            {
                "members": 1,
                "sessions": 0,
                "messages": 1,
                "peerMessages": 1,
                "pending": 0,
            },
            {
                "members": 0,
                "sessions": 1,
                "messages": 1,
                "peerMessages": 0,
                "pending": 1,
            },
            {
                "members": 10**18,
                "sessions": 10**18 + 1,
                "messages": 10**20,
                "peerMessages": 10**20,
                "pending": 10**20 - 1,
            },
        ]
        for _ in range(80):
            scale = rng.choice((0, 1, 10, 10**6, 10**18))
            messages = rng.randint(0, scale)
            samples.append(
                {
                    "members": rng.randint(0, scale),
                    "sessions": rng.randint(0, scale),
                    "messages": messages,
                    "peerMessages": rng.randint(0, messages),
                    "pending": rng.randint(0, messages),
                }
            )

        for idx, sample in enumerate(samples):
            keys = list(EXPECTED_ORDER)
            rng.shuffle(keys)
            shuffled = {key: sample[key] for key in keys}

            style = idx % 4
            if style == 0:
                raw = json.dumps(shuffled)
            elif style == 1:
                raw = json.dumps(shuffled, separators=(",", ":"))
            elif style == 2:
                raw = json.dumps(shuffled, indent=2)
            else:
                raw = json.dumps(shuffled, indent=4).replace("\n", "\r\n") + "\r\n"

            with self.subTest(sample_index=idx, style=style):
                self.assertTrue(validate(raw))
                output = metrics_properties(raw)
                self.assertIsInstance(output, str)
                self.assertNotIn("\r", output)
                self.assertTrue(output.endswith("\n"))

                lines = output.split("\n")
                self.assertEqual(lines[-1], "")
                body_lines = lines[:-1]
                self.assertEqual(len(body_lines), len(EXPECTED_ORDER))

                parsed: dict[str, int] = {}
                actual_keys: list[str] = []
                for line in body_lines:
                    key, sep, value_text = line.partition("=")
                    self.assertEqual(sep, "=")
                    self.assertRegex(value_text, DECIMAL_INT_RE)
                    actual_keys.append(key)
                    parsed[key] = int(value_text)

                self.assertEqual(tuple(actual_keys), EXPECTED_ORDER)
                self.assertEqual(parsed, sample)

                canonical_json = json.dumps(parsed)
                self.assertTrue(validate(canonical_json))
                self.assertEqual(metrics_properties(canonical_json), output)


if __name__ == "__main__":
    unittest.main()
