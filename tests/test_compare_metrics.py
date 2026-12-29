'''Unit tests for tools.compare_metrics.'''

from __future__ import annotations

import io
import json
import sys
import unittest
from unittest import mock

from tools import compare_metrics as compare_module
from tools.compare_metrics import compare_metrics, main
from tools.validate_metrics import validate


LF = chr(10)
CR = chr(13)
CRLF = CR + LF

FIELDS = ('members', 'sessions', 'messages', 'peerMessages', 'pending')
BASE_METRICS = {
    'members': 1,
    'sessions': 2,
    'messages': 5,
    'peerMessages': 3,
    'pending': 2,
}


def snapshot(**overrides):
    data = dict(BASE_METRICS)
    data.update(overrides)
    return data


def as_json(data):
    return json.dumps(data)


def raw_snapshot(field, raw_value, **overrides):
    data = dict(BASE_METRICS)
    data.update(overrides)
    parts = []
    for name in FIELDS:
        literal = raw_value if name == field else json.dumps(data[name])
        parts.append(f'"{name}": {literal}')
    return '{' + ', '.join(parts) + '}'


class _FailingStdin:
    def __init__(self, error):
        self._error = error

    def read(self):
        raise self._error


def run_main(stdin_stream):
    stdout = io.StringIO()
    with mock.patch.object(sys, 'stdin', stdin_stream), mock.patch.object(
        sys, 'stdout', stdout
    ):
        status = main()
    return status, stdout.getvalue()


def run_main_text(text):
    return run_main(io.StringIO(text))


class CompareMetricsFunctionTests(unittest.TestCase):
    def assert_changes(self, result, expected):
        self.assertIsInstance(result, dict)
        self.assertEqual(set(result), set(FIELDS))
        self.assertEqual(len(result), 5)
        for field in FIELDS:
            self.assertIs(type(result[field]), int)
        self.assertEqual(result, expected)

    def test_positive_deltas(self):
        before = as_json(BASE_METRICS)
        after = as_json(snapshot(members=4, sessions=5, messages=9, peerMessages=7, pending=6))
        expected = {'members': 3, 'sessions': 3, 'messages': 4, 'peerMessages': 4, 'pending': 4}
        self.assert_changes(compare_metrics(before, after), expected)

    def test_negative_deltas(self):
        before = as_json(snapshot(members=5, sessions=5, messages=10, peerMessages=8, pending=9))
        after = as_json(snapshot(members=2, sessions=1, messages=4, peerMessages=3, pending=2))
        expected = {'members': -3, 'sessions': -4, 'messages': -6, 'peerMessages': -5, 'pending': -7}
        self.assert_changes(compare_metrics(before, after), expected)

    def test_zero_deltas(self):
        before = as_json(BASE_METRICS)
        after = as_json(BASE_METRICS)
        expected = {field: 0 for field in FIELDS}
        self.assert_changes(compare_metrics(before, after), expected)

    def test_mixed_positive_negative_and_zero_deltas(self):
        before = as_json(snapshot(members=5, sessions=5, messages=10, peerMessages=5, pending=5))
        after = as_json(snapshot(members=7, sessions=3, messages=10, peerMessages=8, pending=2))
        expected = {'members': 2, 'sessions': -2, 'messages': 0, 'peerMessages': 3, 'pending': -3}
        self.assert_changes(compare_metrics(before, after), expected)

    def test_equal_peer_and_pending_boundaries_are_valid(self):
        before = as_json(snapshot(members=0, sessions=0, messages=0, peerMessages=0, pending=0))
        after = as_json(snapshot(members=0, sessions=0, messages=5, peerMessages=5, pending=5))
        expected = {'members': 0, 'sessions': 0, 'messages': 5, 'peerMessages': 5, 'pending': 5}
        self.assert_changes(compare_metrics(before, after), expected)


class CompareMetricsValidationReuseTests(unittest.TestCase):
    def test_uses_validate_metrics_validate_for_both_inputs(self):
        self.assertIs(compare_module.validate, validate)
        before = as_json(BASE_METRICS)
        after = as_json(snapshot(members=4))
        with mock.patch.object(
            compare_module, 'validate', wraps=validate
        ) as spy:
            result = compare_metrics(before, after)
        self.assertEqual(spy.call_args_list, [mock.call(before), mock.call(after)])
        self.assertEqual(result['members'], 3)

    def test_false_result_from_validate_raises_value_error(self):
        valid = as_json(BASE_METRICS)
        with mock.patch.object(
            compare_module, 'validate', return_value=False
        ) as spy:
            with self.assertRaises(ValueError):
                compare_metrics(valid, valid)
        self.assertGreaterEqual(spy.call_count, 1)


class CompareMetricsInvalidInputTests(unittest.TestCase):
    @staticmethod
    def invalid_snapshots():
        cases = {
            'empty': '',
            'whitespace_only': '   ',
            'invalid_syntax_open_brace': '{',
            'invalid_syntax_word': 'not json',
            'invalid_syntax_trailing_comma': (
                '{"members": 1, "sessions": 2, "messages": 5, '
                '"peerMessages": 3, "pending": 2,}'
            ),
            'non_dict_list': '[]',
            'non_dict_number': '123',
            'non_dict_string': '"metrics"',
            'non_dict_null': 'null',
            'non_dict_bool': 'true',
        }
        for field in FIELDS:
            missing = dict(BASE_METRICS)
            del missing[field]
            cases['missing_' + field] = as_json(missing)

        extra = dict(BASE_METRICS)
        extra['extra'] = 1
        cases['extra_field'] = as_json(extra)

        cases['duplicate_key'] = (
            '{"members": 1, "sessions": 2, "messages": 5, '
            '"peerMessages": 3, "pending": 2, "pending": 4}'
        )

        float_literals = {
            'members': '1.0',
            'sessions': '2.0',
            'messages': '5.0',
            'peerMessages': '3.0',
            'pending': '2.0',
        }
        for field, literal in float_literals.items():
            cases['float_' + field] = raw_snapshot(field, literal)
        cases['float_exponent'] = raw_snapshot(
            'messages', '5e0', peerMessages=0, pending=0
        )

        for field in FIELDS:
            if field == 'messages':
                overrides = {'peerMessages': 0, 'pending': 0}
            else:
                overrides = {}
            cases['bool_true_' + field] = raw_snapshot(
                field, 'true', **overrides
            )
            cases['bool_false_' + field] = raw_snapshot(
                field, 'false', **overrides
            )

        for field in FIELDS:
            data = dict(BASE_METRICS)
            data[field] = -1
            if field == 'messages':
                data['peerMessages'] = -1
                data['pending'] = -1
            cases['negative_' + field] = as_json(data)

        cases['nan_members'] = raw_snapshot('members', 'NaN')
        cases['infinity_sessions'] = raw_snapshot('sessions', 'Infinity')
        cases['negative_infinity_messages'] = raw_snapshot(
            'messages', '-Infinity', peerMessages=0, pending=0
        )
        cases['nan_pending'] = raw_snapshot('pending', 'NaN')

        cases['peer_messages_exceeds_messages'] = as_json(
            snapshot(peerMessages=6)
        )
        cases['pending_exceeds_messages'] = as_json(snapshot(pending=6))

        return cases

    def test_compare_metrics_rejects_invalid_snapshots(self):
        valid = as_json(BASE_METRICS)
        for name, invalid in self.invalid_snapshots().items():
            with self.subTest(case=name, position='before'):
                with self.assertRaises(ValueError):
                    compare_metrics(invalid, valid)
            with self.subTest(case=name, position='after'):
                with self.assertRaises(ValueError):
                    compare_metrics(valid, invalid)
            with self.subTest(case=name, position='both'):
                with self.assertRaises(ValueError):
                    compare_metrics(invalid, invalid)

    def test_compare_metrics_rejects_non_string_inputs(self):
        valid = as_json(BASE_METRICS)
        non_strings = (
            None,
            123,
            1.5,
            True,
            False,
            [],
            {},
            BASE_METRICS,
            b'{}',
            object(),
        )
        for value in non_strings:
            with self.subTest(value=repr(value), position='before'):
                with self.assertRaises(ValueError):
                    compare_metrics(value, valid)
            with self.subTest(value=repr(value), position='after'):
                with self.assertRaises(ValueError):
                    compare_metrics(valid, value)
            with self.subTest(value=repr(value), position='both'):
                with self.assertRaises(ValueError):
                    compare_metrics(value, value)


class MainSuccessTests(unittest.TestCase):
    def test_main_success_with_supported_line_endings(self):
        cases = (
            (
                'positive',
                snapshot(members=1, sessions=2, messages=5, peerMessages=3, pending=2),
                snapshot(members=4, sessions=5, messages=9, peerMessages=7, pending=6),
                {'members': 3, 'sessions': 3, 'messages': 4, 'peerMessages': 4, 'pending': 4},
            ),
            (
                'negative',
                snapshot(members=5, sessions=5, messages=10, peerMessages=8, pending=9),
                snapshot(members=2, sessions=1, messages=4, peerMessages=3, pending=2),
                {'members': -3, 'sessions': -4, 'messages': -6, 'peerMessages': -5, 'pending': -7},
            ),
            (
                'mixed_with_zero',
                snapshot(members=5, sessions=5, messages=10, peerMessages=5, pending=5),
                snapshot(members=7, sessions=3, messages=10, peerMessages=8, pending=2),
                {'members': 2, 'sessions': -2, 'messages': 0, 'peerMessages': 3, 'pending': -3},
            ),
        )
        for case_name, before_data, after_data, expected in cases:
            before = as_json(before_data)
            after = as_json(after_data)
            inputs = (
                ('no_trailing_newline', before + LF + after),
                ('lf_trailing_newline', before + LF + after + LF),
                ('crlf_trailing_newline', before + CRLF + after + CRLF),
            )
            for ending, text in inputs:
                with self.subTest(case=case_name, ending=ending):
                    status, output = run_main_text(text)
                    self.assertEqual(status, 0)
                    self.assertEqual(output.count(LF), 1)
                    self.assertTrue(output.endswith(LF))
                    self.assertNotIn(CR, output)
                    payload = json.loads(output)
                    self.assertEqual(payload, expected)
                    for field in FIELDS:
                        self.assertIs(type(payload[field]), int)


class MainFailureTests(unittest.TestCase):
    def assert_main_failure(self, stdin_stream):
        status, output = run_main(stdin_stream)
        self.assertEqual(status, 1)
        self.assertEqual(output, 'INVALID' + LF)

    def test_main_rejects_invalid_stream_shapes(self):
        before_data = dict(BASE_METRICS)
        after_data = snapshot(members=4)
        before = as_json(before_data)
        after = as_json(after_data)
        pretty_before = json.dumps(before_data, indent=2)
        pretty_after = json.dumps(after_data, indent=2)
        invalid_inputs = {
            'empty': '',
            'whitespace_only': '   ',
            'single_line_without_newline': before,
            'single_line_with_newline': before + LF,
            'three_lines': before + LF + after + LF + before + LF,
            'three_lines_without_final_newline': before + LF + after + LF + before,
            'extra_blank_line_after_two_lines': before + LF + after + LF + LF,
            'extra_blank_line_after_two_crlf_lines': (
                before + CRLF + after + CRLF + CRLF
            ),
            'cross_line_json_first': pretty_before + LF + after,
            'cross_line_json_second': before + LF + pretty_after,
            'lone_carriage_return': before + CR + after,
        }
        for name, text in invalid_inputs.items():
            with self.subTest(input=name):
                self.assert_main_failure(io.StringIO(text))

    def test_main_rejects_invalid_json_lines(self):
        before = as_json(BASE_METRICS)
        after = as_json(snapshot(members=4))
        invalid_metrics = (
            '{"members": 1, "sessions": 2, "messages": 5, '
            '"peerMessages": 3}'
        )
        invalid_inputs = {
            'first_line_invalid_syntax': 'not json' + LF + after,
            'first_line_invalid_syntax_trailing_newline': (
                'not json' + LF + after + LF
            ),
            'second_line_invalid_syntax': before + LF + 'not json',
            'both_lines_invalid_syntax': 'not json' + LF + '{bad',
            'first_line_invalid_metrics': invalid_metrics + LF + after,
            'second_line_invalid_metrics': before + LF + invalid_metrics,
            'both_lines_invalid_metrics': (
                invalid_metrics + LF + invalid_metrics
            ),
        }
        for name, text in invalid_inputs.items():
            with self.subTest(input=name):
                self.assert_main_failure(io.StringIO(text))

    def test_main_rejects_stdin_read_errors(self):
        errors = (
            OSError('read failed'),
            UnicodeError('unicode failure'),
            UnicodeDecodeError('utf-8', b'x', 0, 1, 'invalid byte'),
        )
        for error in errors:
            with self.subTest(error=type(error).__name__):
                self.assert_main_failure(_FailingStdin(error))


if __name__ == '__main__':
    unittest.main()
