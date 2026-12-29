"""Unittest suite for tools.metrics_markdown.metrics_markdown."""

import itertools
import json
import unittest

from tools.metrics_markdown import metrics_markdown


FIELDS = ("members", "sessions", "messages", "peerMessages", "pending")
VALID_BASE = {
    "members": 1,
    "sessions": 2,
    "messages": 10,
    "peerMessages": 3,
    "pending": 4,
}


def _raw_document(tokens=None):
    """Build a metrics JSON document with selected raw value tokens."""
    values = {
        "members": "0",
        "sessions": "0",
        "messages": "100",
        "peerMessages": "0",
        "pending": "0",
    }
    if tokens is not None:
        values.update(tokens)
    return (
        "{"
        f'"members": {values["members"]}, '
        f'"sessions": {values["sessions"]}, '
        f'"messages": {values["messages"]}, '
        f'"peerMessages": {values["peerMessages"]}, '
        f'"pending": {values["pending"]}'
        "}"
    )


class MetricsMarkdownValidTests(unittest.TestCase):
    def test_all_zero_values_exact_table(self):
        text = (
            '{"members": 0, "sessions": 0, "messages": 0, '
            '"peerMessages": 0, "pending": 0}'
        )
        expected = (
            "| Field | Value |\n"
            "| --- | --- |\n"
            "| members | 0 |\n"
            "| sessions | 0 |\n"
            "| messages | 0 |\n"
            "| peerMessages | 0 |\n"
            "| pending | 0 |"
        )
        self.assertEqual(metrics_markdown(text), expected)

    def test_positive_values_exact_table_regardless_of_input_order(self):
        text = (
            '{"pending": 4, "members": 1, "peerMessages": 3, '
            '"messages": 10, "sessions": 2}'
        )
        expected = (
            "| Field | Value |\n"
            "| --- | --- |\n"
            "| members | 1 |\n"
            "| sessions | 2 |\n"
            "| messages | 10 |\n"
            "| peerMessages | 3 |\n"
            "| pending | 4 |"
        )
        self.assertEqual(metrics_markdown(text), expected)

    def test_all_input_key_orders_produce_fixed_row_order(self):
        expected = (
            "| Field | Value |\n"
            "| --- | --- |\n"
            "| members | 7 |\n"
            "| sessions | 11 |\n"
            "| messages | 101 |\n"
            "| peerMessages | 53 |\n"
            "| pending | 29 |"
        )
        values = {
            "members": 7,
            "sessions": 11,
            "messages": 101,
            "peerMessages": 53,
            "pending": 29,
        }
        for order in itertools.permutations(FIELDS):
            with self.subTest(order=order):
                text = json.dumps({key: values[key] for key in order})
                self.assertEqual(metrics_markdown(text), expected)

    def test_whitespace_and_indentation_do_not_change_output(self):
        text = json.dumps(VALID_BASE, indent=2)
        expected = (
            "| Field | Value |\n"
            "| --- | --- |\n"
            "| members | 1 |\n"
            "| sessions | 2 |\n"
            "| messages | 10 |\n"
            "| peerMessages | 3 |\n"
            "| pending | 4 |"
        )
        self.assertEqual(metrics_markdown(text), expected)

    def test_invariant_boundaries_are_valid(self):
        cases = (
            {"members": 0, "sessions": 0, "messages": 0, "peerMessages": 0, "pending": 0},
            {"members": 0, "sessions": 0, "messages": 5, "peerMessages": 5, "pending": 0},
            {"members": 0, "sessions": 0, "messages": 5, "peerMessages": 0, "pending": 5},
            {"members": 0, "sessions": 0, "messages": 5, "peerMessages": 5, "pending": 5},
            {"members": 100, "sessions": 1000, "messages": 2, "peerMessages": 1, "pending": 1},
        )
        for values in cases:
            with self.subTest(values=values):
                expected = (
                    "| Field | Value |\n"
                    "| --- | --- |\n"
                    f"| members | {values['members']} |\n"
                    f"| sessions | {values['sessions']} |\n"
                    f"| messages | {values['messages']} |\n"
                    f"| peerMessages | {values['peerMessages']} |\n"
                    f"| pending | {values['pending']} |"
                )
                self.assertEqual(metrics_markdown(json.dumps(values)), expected)

    def test_large_integers_are_rendered_verbatim(self):
        large = 10**30
        values = {
            "members": large,
            "sessions": large + 1,
            "messages": large + 2,
            "peerMessages": large + 1,
            "pending": large,
        }
        expected = (
            "| Field | Value |\n"
            "| --- | --- |\n"
            f"| members | {large} |\n"
            f"| sessions | {large + 1} |\n"
            f"| messages | {large + 2} |\n"
            f"| peerMessages | {large + 1} |\n"
            f"| pending | {large} |"
        )
        self.assertEqual(metrics_markdown(json.dumps(values)), expected)


class MetricsMarkdownInvalidTests(unittest.TestCase):
    def _assert_invalid(self, value):
        with self.assertRaises(ValueError):
            metrics_markdown(value)

    def test_malformed_json_raises_value_error(self):
        documents = (
            "",
            "   ",
            "{",
            "}",
            "not json",
            '{"members": 0, "sessions": 0, "messages": 0, "peerMessages": 0, "pending": 0',
            '{"members": 0, "sessions": 0, "messages": 0, "peerMessages": 0, "pending": 0,}',
            '{"members": 0, "sessions": 0, "messages": 0, "peerMessages": 0, "pending": 0} trailing',
            '{"members": 0, "sessions": 0, "messages": 0, "peerMessages": 0, "pending": 0} {}',
            '{"members": 0; "sessions": 0, "messages": 0, "peerMessages": 0, "pending": 0}',
        )
        for document in documents:
            with self.subTest(document=document):
                self._assert_invalid(document)

    def test_non_string_input_raises_value_error(self):
        valid_text = json.dumps(VALID_BASE)
        inputs = (
            None,
            0,
            1,
            -1,
            3.14,
            True,
            False,
            {},
            {"members": 1, "sessions": 2, "messages": 10, "peerMessages": 3, "pending": 4},
            {"members": 1},
            [],
            [valid_text],
            b'{"members": 1, "sessions": 2, "messages": 10, "peerMessages": 3, "pending": 4}',
            bytearray(valid_text, "utf-8"),
        )
        for value in inputs:
            with self.subTest(value_type=type(value).__name__):
                self._assert_invalid(value)

    def test_non_object_json_raises_value_error(self):
        documents = (
            "null",
            "true",
            "false",
            "0",
            "-1",
            "1.5",
            "1e2",
            '"text"',
            "[]",
            "[1, 2, 3]",
            '["members", "sessions", "messages", "peerMessages", "pending"]',
        )
        for document in documents:
            with self.subTest(document=document):
                self._assert_invalid(document)

    def test_missing_fields_raise_value_error(self):
        documents = ["{}"]
        for missing in FIELDS:
            data = {field: VALID_BASE[field] for field in FIELDS if field != missing}
            documents.append(json.dumps(data))
        for document in documents:
            with self.subTest(document=document):
                self._assert_invalid(document)

    def test_extra_fields_raise_value_error(self):
        extras = (
            {"extra": 0},
            {"Members": 1},
            {"pendingCount": 0},
            {"": 0},
        )
        for extra in extras:
            data = dict(VALID_BASE)
            data.update(extra)
            with self.subTest(extra=extra):
                self._assert_invalid(json.dumps(data))

    def test_duplicate_keys_raise_value_error(self):
        documents = (
            '{"members": 1, "members": 2, "sessions": 2, "messages": 10, "peerMessages": 3, "pending": 4}',
            '{"members": 1, "sessions": 2, "sessions": 3, "messages": 10, "peerMessages": 3, "pending": 4}',
            '{"members": 1, "sessions": 2, "messages": 10, "peerMessages": 3, "pending": 4, "pending": 5}',
            '{"members": 1, "sessions": 2, "messages": 10, "peerMessages": 3, "pending": 4, "extra": 0, "extra": 1}',
            '{"members": 1, "sessions": 2, "messages": 10, "peerMessages": 3, "pending": 4, "extra": 0, "extra": 0}',
        )
        for document in documents:
            with self.subTest(document=document):
                self._assert_invalid(document)

    def test_boolean_values_raise_value_error(self):
        for field in FIELDS:
            for value in (True, False):
                data = dict(VALID_BASE)
                data[field] = value
                with self.subTest(field=field, value=value):
                    self._assert_invalid(json.dumps(data))

    def test_float_values_raise_value_error(self):
        tokens = ("0.0", "1.0", "-1.0", "1.5", "1e2", "1E+2", "2.5e-1")
        for field in FIELDS:
            for token in tokens:
                document = _raw_document({field: token})
                with self.subTest(field=field, token=token):
                    self._assert_invalid(document)

    def test_negative_integer_values_raise_value_error(self):
        for field in FIELDS:
            for value in (-1, -10, -(10**30)):
                data = dict(VALID_BASE)
                data[field] = value
                with self.subTest(field=field, value=value):
                    self._assert_invalid(json.dumps(data))

    def test_nan_and_infinity_raise_value_error(self):
        for field in FIELDS:
            for token in ("NaN", "Infinity", "-Infinity"):
                document = _raw_document({field: token})
                with self.subTest(field=field, token=token):
                    self._assert_invalid(document)

    def test_peer_messages_exceeding_messages_raises_value_error(self):
        cases = (
            {"members": 1, "sessions": 2, "messages": 5, "peerMessages": 6, "pending": 0},
            {"members": 1, "sessions": 2, "messages": 0, "peerMessages": 1, "pending": 0},
            {"members": 1, "sessions": 2, "messages": 5, "peerMessages": 6, "pending": 5},
            {"members": 100, "sessions": 1000, "messages": 100, "peerMessages": 101, "pending": 100},
        )
        for values in cases:
            with self.subTest(values=values):
                self._assert_invalid(json.dumps(values))

    def test_pending_exceeding_messages_raises_value_error(self):
        cases = (
            {"members": 1, "sessions": 2, "messages": 5, "peerMessages": 0, "pending": 6},
            {"members": 1, "sessions": 2, "messages": 0, "peerMessages": 0, "pending": 1},
            {"members": 1, "sessions": 2, "messages": 5, "peerMessages": 5, "pending": 6},
            {"members": 100, "sessions": 1000, "messages": 100, "peerMessages": 100, "pending": 101},
        )
        for values in cases:
            with self.subTest(values=values):
                self._assert_invalid(json.dumps(values))

    def test_both_invariants_violated_raises_value_error(self):
        cases = (
            {"members": 1, "sessions": 2, "messages": 3, "peerMessages": 4, "pending": 5},
            {"members": 0, "sessions": 0, "messages": 0, "peerMessages": 1, "pending": 1},
        )
        for values in cases:
            with self.subTest(values=values):
                self._assert_invalid(json.dumps(values))


if __name__ == "__main__":
    unittest.main()
