"""Independent unit tests for tools.merge_metrics."""

from __future__ import annotations

import io
import json
import runpy
import sys
import unittest
import warnings
from unittest import mock

import tools.merge_metrics as merge_metrics_module
from tools.merge_metrics import main, merge_metrics
from tools.validate_metrics import validate

EXPECTED_FIELDS: frozenset[str] = frozenset(
    {
        "members",
        "sessions",
        "messages",
        "peerMessages",
        "pending",
    }
)


def _make_batch(
    members: int,
    sessions: int,
    messages: int,
    peer_messages: int,
    pending: int,
) -> str:
    return json.dumps(
        {
            "members": members,
            "sessions": sessions,
            "messages": messages,
            "peerMessages": peer_messages,
            "pending": pending,
        },
        separators=(",", ":"),
    )


def _run_main(stdin_text: str) -> tuple[int, str, str]:
    stdin = io.StringIO(stdin_text)
    stdout = io.StringIO()
    stderr = io.StringIO()
    with mock.patch.object(sys, "stdin", stdin), mock.patch.object(
        sys, "stdout", stdout
    ), mock.patch.object(sys, "stderr", stderr):
        code = main()
    return code, stdout.getvalue(), stderr.getvalue()


class TestMergeMetrics(unittest.TestCase):
    """Tests for merge_metrics(texts)."""

    def _assert_metrics_dict(
        self, actual: dict[str, int], expected: dict[str, int]
    ) -> None:
        self.assertIsInstance(actual, dict)
        self.assertEqual(set(actual.keys()), EXPECTED_FIELDS)
        self.assertEqual(actual, expected)
        for field in EXPECTED_FIELDS:
            self.assertIs(type(actual[field]), int)

    def test_single_batch(self) -> None:
        batch = _make_batch(3, 5, 10, 4, 2)
        result = merge_metrics([batch])
        self._assert_metrics_dict(
            result,
            {
                "members": 3,
                "sessions": 5,
                "messages": 10,
                "peerMessages": 4,
                "pending": 2,
            },
        )

    def test_single_batch_with_reordered_keys_and_whitespace(self) -> None:
        raw = (
            ' { "pending": 7, "peerMessages": 7, "messages": 7, '
            '"sessions": 2, "members": 1 } '
        )
        result = merge_metrics([raw])
        self._assert_metrics_dict(
            result,
            {
                "members": 1,
                "sessions": 2,
                "messages": 7,
                "peerMessages": 7,
                "pending": 7,
            },
        )

    def test_multiple_batches_sums_independently(self) -> None:
        batches = [
            _make_batch(2, 4, 15, 6, 3),
            _make_batch(5, 9, 40, 12, 8),
            _make_batch(1, 0, 5, 5, 5),
            _make_batch(0, 0, 0, 0, 0),
        ]
        original = list(batches)
        result = merge_metrics(batches)
        self.assertEqual(batches, original)
        self._assert_metrics_dict(
            result,
            {
                "members": 8,
                "sessions": 13,
                "messages": 60,
                "peerMessages": 23,
                "pending": 16,
            },
        )

    def test_batch_order_does_not_affect_totals(self) -> None:
        b1 = _make_batch(4, 1, 9, 3, 2)
        b2 = _make_batch(7, 8, 21, 10, 5)
        b3 = _make_batch(0, 3, 4, 4, 1)
        expected = {
            "members": 11,
            "sessions": 12,
            "messages": 34,
            "peerMessages": 17,
            "pending": 8,
        }
        self._assert_metrics_dict(merge_metrics([b1, b2, b3]), expected)
        self._assert_metrics_dict(merge_metrics([b3, b1, b2]), expected)

    def test_all_zero_single_and_multiple_batches(self) -> None:
        zero = _make_batch(0, 0, 0, 0, 0)
        expected = {
            "members": 0,
            "sessions": 0,
            "messages": 0,
            "peerMessages": 0,
            "pending": 0,
        }
        self._assert_metrics_dict(merge_metrics([zero]), expected)
        self._assert_metrics_dict(merge_metrics([zero, zero, zero]), expected)

    def test_large_integers(self) -> None:
        b1 = _make_batch(10**18, 2 * 10**18, 5 * 10**18, 3 * 10**18, 4 * 10**18)
        b2 = _make_batch(7, 11, 13, 13, 0)
        result = merge_metrics([b1, b2])
        self._assert_metrics_dict(
            result,
            {
                "members": 10**18 + 7,
                "sessions": 2 * 10**18 + 11,
                "messages": 5 * 10**18 + 13,
                "peerMessages": 3 * 10**18 + 13,
                "pending": 4 * 10**18,
            },
        )

    def test_empty_and_non_list_inputs_raise_value_error(self) -> None:
        valid = _make_batch(1, 1, 1, 0, 0)
        invalid_containers: list[object] = [
            [],
            None,
            "",
            valid,
            (valid,),
            {valid},
            {"batch": valid},
            (x for x in [valid]),
        ]
        for bad_input in invalid_containers:
            with self.subTest(bad_input=repr(bad_input)):
                with self.assertRaises(ValueError):
                    merge_metrics(bad_input)  # type: ignore[arg-type]

    def test_non_string_batch_elements_raise_value_error(self) -> None:
        valid = _make_batch(1, 1, 1, 0, 0)
        bad_elements: list[object] = [
            None,
            123,
            True,
            {
                "members": 0,
                "sessions": 0,
                "messages": 0,
                "peerMessages": 0,
                "pending": 0,
            },
            valid.encode("utf-8"),
        ]
        for elem in bad_elements:
            with self.subTest(elem=repr(elem)):
                with self.assertRaises(ValueError):
                    merge_metrics([elem])  # type: ignore[list-item]
                with self.assertRaises(ValueError):
                    merge_metrics([valid, elem])  # type: ignore[list-item]

    def test_mixed_valid_and_invalid_batches_raise_value_error(self) -> None:
        valid1 = _make_batch(1, 2, 5, 2, 1)
        valid2 = _make_batch(2, 3, 6, 1, 1)
        invalid_samples = [
            "",
            "   ",
            "{not json}",
            "[]",
            "null",
            "42",
            valid1 + " {}",
        ]
        for bad in invalid_samples:
            for seq in ([bad], [bad, valid1], [valid1, bad], [valid1, bad, valid2]):
                with self.subTest(bad=bad, length=len(seq)):
                    with self.assertRaises(ValueError):
                        merge_metrics(seq)

    def test_duplicate_keys_rejected(self) -> None:
        valid = _make_batch(1, 1, 2, 1, 0)
        duplicates = [
            '{"members":1,"members":1,"sessions":1,"messages":2,"peerMessages":1,"pending":0}',
            '{"members":-1,"members":1,"sessions":1,"messages":2,"peerMessages":1,"pending":0}',
            '{"members":1,"sessions":1,"messages":2,"peerMessages":1,"pending":0,"pending":0}',
        ]
        for raw in duplicates:
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError):
                    merge_metrics([raw])
                with self.assertRaises(ValueError):
                    merge_metrics([valid, raw])

    def test_field_constraints_missing_extra_and_case(self) -> None:
        base = {
            "members": 1,
            "sessions": 1,
            "messages": 2,
            "peerMessages": 1,
            "pending": 1,
        }
        for field in EXPECTED_FIELDS:
            missing = {k: v for k, v in base.items() if k != field}
            with self.subTest(missing=field):
                with self.assertRaises(ValueError):
                    merge_metrics([json.dumps(missing)])

        extra = dict(base, extra=0)
        wrong_case = {
            "members": 1,
            "sessions": 1,
            "messages": 2,
            "peermessages": 1,
            "pending": 1,
        }
        for payload in ({}, extra, wrong_case):
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    merge_metrics([json.dumps(payload)])

    def test_type_constraints_rejected(self) -> None:
        raw_cases = [
            '{"members":true,"sessions":0,"messages":0,"peerMessages":0,"pending":0}',
            '{"members":0,"sessions":false,"messages":0,"peerMessages":0,"pending":0}',
            '{"members":0,"sessions":0,"messages":1,"peerMessages":true,"pending":0}',
            '{"members":0,"sessions":0,"messages":1,"peerMessages":0,"pending":false}',
            '{"members":1.0,"sessions":0,"messages":0,"peerMessages":0,"pending":0}',
            '{"members":0,"sessions":0.0,"messages":0,"peerMessages":0,"pending":0}',
            '{"members":0,"sessions":0,"messages":1e2,"peerMessages":0,"pending":0}',
            '{"members":0,"sessions":0,"messages":1.5,"peerMessages":0,"pending":0}',
            '{"members":"1","sessions":0,"messages":0,"peerMessages":0,"pending":0}',
            '{"members":0,"sessions":null,"messages":0,"peerMessages":0,"pending":0}',
            '{"members":[],"sessions":0,"messages":0,"peerMessages":0,"pending":0}',
            '{"members":{},"sessions":0,"messages":0,"peerMessages":0,"pending":0}',
            '{"members":NaN,"sessions":0,"messages":0,"peerMessages":0,"pending":0}',
            '{"members":Infinity,"sessions":0,"messages":0,"peerMessages":0,"pending":0}',
            '{"members":-Infinity,"sessions":0,"messages":0,"peerMessages":0,"pending":0}',
        ]
        for raw in raw_cases:
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError):
                    merge_metrics([raw])

    def test_numeric_constraints_rejected(self) -> None:
        for field in EXPECTED_FIELDS:
            payload = {
                "members": 1,
                "sessions": 1,
                "messages": 5,
                "peerMessages": 1,
                "pending": 1,
            }
            payload[field] = -1
            with self.subTest(negative_field=field):
                with self.assertRaises(ValueError):
                    merge_metrics([json.dumps(payload)])

        invalid_relations = [
            _make_batch(1, 1, 3, 4, 0),
            _make_batch(1, 1, 0, 1, 0),
            _make_batch(1, 1, 3, 0, 4),
            _make_batch(1, 1, 0, 0, 1),
        ]
        for raw in invalid_relations:
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError):
                    merge_metrics([raw])

        generous_batch = _make_batch(1, 1, 100, 0, 0)
        violating_batch = _make_batch(1, 1, 1, 2, 0)
        with self.assertRaises(ValueError):
            merge_metrics([generous_batch, violating_batch])

        violating_pending_batch = _make_batch(1, 1, 1, 0, 2)
        with self.assertRaises(ValueError):
            merge_metrics([generous_batch, violating_pending_batch])

    def test_reuses_validate_from_validate_metrics(self) -> None:
        self.assertIs(merge_metrics_module.validate, validate)
        b1 = _make_batch(1, 2, 3, 1, 2)
        b2 = _make_batch(2, 3, 4, 2, 1)
        with mock.patch.object(
            merge_metrics_module, "validate", wraps=validate
        ) as spy:
            result = merge_metrics([b1, b2])
        self.assertEqual(spy.call_args_list, [mock.call(b1), mock.call(b2)])
        self._assert_metrics_dict(
            result,
            {
                "members": 3,
                "sessions": 5,
                "messages": 7,
                "peerMessages": 3,
                "pending": 3,
            },
        )


class TestMergeMetricsCLI(unittest.TestCase):
    """In-process CLI tests for main() and python -m tools.merge_metrics."""

    def _run_module_as_main(self, stdin_text: str) -> tuple[object, str, str]:
        stdin = io.StringIO(stdin_text)
        stdout = io.StringIO()
        stderr = io.StringIO()
        with mock.patch.dict(sys.modules):
            sys.modules.pop("tools.merge_metrics", None)
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                with mock.patch.object(sys, "stdin", stdin), mock.patch.object(
                    sys, "stdout", stdout
                ), mock.patch.object(sys, "stderr", stderr):
                    with self.assertRaises(SystemExit) as ctx:
                        runpy.run_module(
                            "tools.merge_metrics", run_name="__main__"
                        )
        self.assertEqual(caught, [])
        return ctx.exception.code, stdout.getvalue(), stderr.getvalue()

    def test_main_single_batch_with_and_without_trailing_newline(self) -> None:
        batch = _make_batch(4, 6, 12, 5, 3)
        expected = {
            "members": 4,
            "sessions": 6,
            "messages": 12,
            "peerMessages": 5,
            "pending": 3,
        }
        for stdin_text in (batch, batch + "\n", batch + "\r\n", batch + "\r"):
            with self.subTest(stdin_text=repr(stdin_text)):
                code, output, err = _run_main(stdin_text)
                self.assertEqual(code, 0)
                self.assertEqual(err, "")
                self.assertTrue(output.endswith("\n"))
                lines = output.splitlines()
                self.assertEqual(len(lines), 1)
                self.assertTrue(validate(lines[0]))
                parsed = json.loads(lines[0])
                self.assertEqual(parsed, expected)
                for value in parsed.values():
                    self.assertIs(type(value), int)

    def test_main_multiple_batches(self) -> None:
        b1 = _make_batch(3, 7, 20, 9, 4)
        b2 = _make_batch(6, 11, 30, 15, 10)
        b3 = _make_batch(0, 2, 0, 0, 0)
        expected = {
            "members": 9,
            "sessions": 20,
            "messages": 50,
            "peerMessages": 24,
            "pending": 14,
        }
        for stdin_text in (
            f"{b1}\n{b2}\n{b3}\n",
            f"{b1}\n{b2}\n{b3}",
            f"{b1}\r\n{b2}\r\n{b3}\r\n",
            f"{b1}\r{b2}\r{b3}\r",
        ):
            with self.subTest(stdin_text=repr(stdin_text)):
                code, output, err = _run_main(stdin_text)
                self.assertEqual(code, 0)
                self.assertEqual(err, "")
                lines = output.splitlines()
                self.assertEqual(len(lines), 1)
                self.assertTrue(validate(lines[0]))
                self.assertEqual(json.loads(lines[0]), expected)

    def test_main_all_zero_batches(self) -> None:
        zero = _make_batch(0, 0, 0, 0, 0)
        code, output, err = _run_main(f"{zero}\n{zero}\n")
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        lines = output.splitlines()
        self.assertEqual(len(lines), 1)
        self.assertTrue(validate(lines[0]))
        self.assertEqual(
            json.loads(lines[0]),
            {
                "members": 0,
                "sessions": 0,
                "messages": 0,
                "peerMessages": 0,
                "pending": 0,
            },
        )

    def test_main_empty_and_blank_lines_invalid(self) -> None:
        b1 = _make_batch(1, 2, 3, 1, 1)
        b2 = _make_batch(2, 3, 4, 2, 1)
        invalid_inputs = [
            "",
            "\n",
            "\n\n",
            "   \t  \n",
            f"\n{b1}\n",
            f"{b1}\n\n",
            f"{b1}\n\n{b2}\n",
            f"{b1}\n   \n{b2}\n",
            f"{b1}\r\n\r\n{b2}\r\n",
            f"{b1}\r\r{b2}\r",
        ]
        for stdin_text in invalid_inputs:
            with self.subTest(stdin_text=repr(stdin_text)):
                code, output, err = _run_main(stdin_text)
                self.assertEqual(code, 1)
                self.assertEqual(output, "INVALID\n")
                self.assertEqual(err, "")

    def test_main_nonstandard_line_separators_rejected(self) -> None:
        b1 = _make_batch(1, 2, 5, 2, 1)
        b2 = _make_batch(3, 4, 6, 1, 2)
        separators = (
            "\x0b",
            "\x0c",
            "\x1c",
            "\x1d",
            "\x1e",
            "\x85",
            "\u2028",
            "\u2029",
        )
        for sep in separators:
            for stdin_text in (f"{b1}{sep}{b2}\n", f"{b1}{sep}\n", f"{b1}{sep}"):
                with self.subTest(sep=repr(sep), stdin_text=repr(stdin_text)):
                    code, output, err = _run_main(stdin_text)
                    self.assertEqual(code, 1)
                    self.assertEqual(output, "INVALID\n")
                    self.assertEqual(err, "")

    def test_main_invalid_batch_mixed_in_outputs_only_invalid(self) -> None:
        valid = _make_batch(2, 3, 10, 4, 2)
        pretty_multiline = json.dumps(
            {
                "members": 1,
                "sessions": 1,
                "messages": 1,
                "peerMessages": 0,
                "pending": 0,
            },
            indent=2,
        )
        invalid_inputs = [
            f"{valid}\nnot-json\n",
            f'{valid}\n{{"members":1,"members":1,"sessions":1,"messages":1,"peerMessages":0,"pending":0}}\n',
            f"{valid}\n{_make_batch(1, 1, 2, 3, 0)}\n",
            f'{valid}\n{{"members":true,"sessions":0,"messages":0,"peerMessages":0,"pending":0}}\n',
            pretty_multiline + "\n",
        ]
        for stdin_text in invalid_inputs:
            with self.subTest(stdin_text=repr(stdin_text)):
                code, output, err = _run_main(stdin_text)
                self.assertEqual(code, 1)
                self.assertEqual(output, "INVALID\n")
                self.assertEqual(err, "")

    def test_main_sum_exceeds_int_max_str_digits_succeeds(self) -> None:
        get_limit = getattr(sys, "get_int_max_str_digits", None)
        set_limit = getattr(sys, "set_int_max_str_digits", None)
        if get_limit is None or set_limit is None:
            self.skipTest("sys.get_int_max_str_digits is unavailable")
        limit = get_limit()
        if limit <= 0:
            self.skipTest("int_max_str_digits limit is disabled")

        digits = "6" + "0" * (limit - 1)
        expected_messages = 2 * int(digits)
        expected_messages_str = "12" + "0" * (limit - 1)
        batch = (
            f'{{"members":1,"sessions":1,"messages":{digits},'
            '"peerMessages":0,"pending":0}'
        )
        self.assertTrue(validate(batch))
        merged = merge_metrics([batch, batch])
        self.assertEqual(merged["messages"], expected_messages)

        code, output, err = _run_main(f"{batch}\n{batch}\n")
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertEqual(get_limit(), limit)
        self.assertTrue(output.endswith("\n"))
        lines = output.splitlines()
        self.assertEqual(len(lines), 1)
        self.assertEqual(
            json.loads(lines[0], parse_int=str),
            {
                "members": "2",
                "sessions": "2",
                "messages": expected_messages_str,
                "peerMessages": "0",
                "pending": "0",
            },
        )

        set_limit(0)
        try:
            self.assertTrue(validate(lines[0]))
            parsed = json.loads(lines[0])
        finally:
            set_limit(limit)

        self.assertEqual(
            parsed,
            {
                "members": 2,
                "sessions": 2,
                "messages": expected_messages,
                "peerMessages": 0,
                "pending": 0,
            },
        )
        for value in parsed.values():
            self.assertIs(type(value), int)

    def test_main_serialization_errors_output_only_invalid(self) -> None:
        valid = _make_batch(1, 2, 3, 1, 1)
        get_limit = getattr(sys, "get_int_max_str_digits", None)
        previous_limit = get_limit() if get_limit is not None else None
        errors: list[Exception] = [
            ValueError("serialization failed"),
            TypeError("not JSON serializable"),
            OverflowError("integer overflow"),
        ]
        for exc in errors:
            with self.subTest(exc=type(exc).__name__):
                with mock.patch.object(
                    merge_metrics_module.json, "dumps", side_effect=exc
                ):
                    code, output, err = _run_main(f"{valid}\n")
                self.assertEqual(code, 1)
                self.assertEqual(output, "INVALID\n")
                self.assertEqual(err, "")
                if get_limit is not None:
                    self.assertEqual(get_limit(), previous_limit)

    def test_main_stdin_read_errors(self) -> None:
        errors: list[Exception] = [
            OSError("broken pipe"),
            UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte"),
            ValueError("I/O operation on closed file."),
        ]
        for exc in errors:
            with self.subTest(exc=type(exc).__name__):
                failing_stdin = mock.Mock()
                failing_stdin.read.side_effect = exc
                stdout = io.StringIO()
                stderr = io.StringIO()
                with mock.patch.object(
                    sys, "stdin", failing_stdin
                ), mock.patch.object(sys, "stdout", stdout), mock.patch.object(
                    sys, "stderr", stderr
                ):
                    code = main()
                self.assertEqual(code, 1)
                self.assertEqual(stdout.getvalue(), "INVALID\n")
                self.assertEqual(stderr.getvalue(), "")

    def test_run_module_as_main_success(self) -> None:
        b1 = _make_batch(1, 2, 8, 3, 1)
        b2 = _make_batch(4, 5, 12, 7, 6)
        code, output, err = self._run_module_as_main(f"{b1}\n{b2}\n")
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        lines = output.splitlines()
        self.assertEqual(len(lines), 1)
        self.assertTrue(validate(lines[0]))
        self.assertEqual(
            json.loads(lines[0]),
            {
                "members": 5,
                "sessions": 7,
                "messages": 20,
                "peerMessages": 10,
                "pending": 7,
            },
        )

    def test_run_module_as_main_invalid(self) -> None:
        for stdin_text in ("", "\n", "not-json\n"):
            with self.subTest(stdin_text=repr(stdin_text)):
                code, output, err = self._run_module_as_main(stdin_text)
                self.assertEqual(code, 1)
                self.assertEqual(output, "INVALID\n")
                self.assertEqual(err, "")


if __name__ == "__main__":
    unittest.main()
