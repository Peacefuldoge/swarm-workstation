"""Independent contract tests for the offline metrics validator."""

import json
import unittest

from tools.validate_metrics import validate


VALID_METRICS = {
    'members': 3,
    'sessions': 7,
    'messages': 5,
    'peerMessages': 2,
    'pending': 1,
}


class ValidateMetricsTests(unittest.TestCase):
    def assert_validation(self, text, expected):
        result = validate(text)
        self.assertIs(type(result), bool)
        self.assertIs(result, expected)

    def test_valid_metrics(self):
        self.assert_validation(json.dumps(VALID_METRICS), True)

    def test_field_order_and_json_whitespace(self):
        metrics = dict(reversed(list(VALID_METRICS.items())))
        self.assert_validation(' \t\n' + json.dumps(metrics, indent=2) + '\r\n', True)

    def test_all_zero_counts(self):
        self.assert_validation(json.dumps(dict.fromkeys(VALID_METRICS, 0)), True)

    def test_individual_zero_counts(self):
        for field in VALID_METRICS:
            with self.subTest(field=field):
                metrics = VALID_METRICS.copy()
                metrics[field] = 0
                if field == 'messages':
                    metrics.update(peerMessages=0, pending=0)
                self.assert_validation(json.dumps(metrics), True)

    def test_large_nonnegative_integers(self):
        large = 10 ** 100 + 1
        metrics = dict.fromkeys(VALID_METRICS, large)
        self.assert_validation(json.dumps(metrics), True)
        metrics.update(members=large + 1, sessions=large + 2, pending=large - 1)
        self.assert_validation(json.dumps(metrics), True)

    def test_members_and_sessions_are_independent_of_messages(self):
        metrics = dict(VALID_METRICS, members=10, sessions=20, messages=0,
                       peerMessages=0, pending=0)
        self.assert_validation(json.dumps(metrics), True)

    def test_message_counts_may_independently_reach_messages(self):
        limit = VALID_METRICS['messages']
        for peer, pending in ((limit, 0), (0, limit), (limit, limit)):
            with self.subTest(peerMessages=peer, pending=pending):
                metrics = dict(VALID_METRICS, peerMessages=peer, pending=pending)
                self.assert_validation(json.dumps(metrics), True)

    def test_message_counts_cannot_exceed_messages(self):
        for limit in (0, 5, 10 ** 100):
            for field in ('peerMessages', 'pending'):
                with self.subTest(messages=limit, field=field):
                    metrics = dict(VALID_METRICS, messages=limit,
                                   peerMessages=0, pending=0)
                    metrics[field] = limit + 1
                    self.assert_validation(json.dumps(metrics), False)

    def test_missing_fields(self):
        self.assert_validation('{}', False)
        for field in VALID_METRICS:
            with self.subTest(field=field):
                metrics = VALID_METRICS.copy()
                del metrics[field]
                self.assert_validation(json.dumps(metrics), False)

    def test_extra_fields(self):
        for field in ('extra', 'Members', 'peer_messages', '', '__proto__'):
            with self.subTest(field=field):
                metrics = VALID_METRICS.copy()
                metrics[field] = 0
                self.assert_validation(json.dumps(metrics), False)

    def test_incorrect_field_names_with_exactly_five_keys(self):
        for field in VALID_METRICS:
            with self.subTest(field=field):
                metrics = VALID_METRICS.copy()
                metrics[field.upper()] = metrics.pop(field)
                self.assert_validation(json.dumps(metrics), False)

    def test_non_object_top_level(self):
        for value in (None, True, False, 0, -1, 1.5, '', 'metrics', [],
                      [VALID_METRICS], json.dumps(VALID_METRICS)):
            with self.subTest(value=value):
                self.assert_validation(json.dumps(value), False)

    def test_invalid_json(self):
        valid = json.dumps(VALID_METRICS)
        invalid_inputs = (
            '', '   \t\r\n', 'not JSON', '{', '}', '[', '{]',
            valid[:-1], valid[:-1] + ',}', valid + ' trailing',
            valid + '\n' + valid, '\ufeff' + valid,
            valid.replace('"members"', "'members'"),
            valid.replace('"members"', 'members'),
            valid.replace('"members": 3', '"members": 03'),
            valid.replace('"members": 3', '"members": +3'),
            valid.replace('"members": 3', '"members": /* count */ 3'),
        )
        for text in invalid_inputs:
            with self.subTest(text=text):
                self.assert_validation(text, False)

    def test_duplicate_keys_even_when_values_are_valid(self):
        valid = json.dumps(VALID_METRICS)
        for field, value in VALID_METRICS.items():
            for duplicate in (value, value + 1):
                with self.subTest(field=field, duplicate=duplicate):
                    text = valid[:-1] + ', ' + json.dumps(field) + ': ' + str(duplicate) + '}'
                    self.assert_validation(text, False)

    def test_duplicate_key_with_unicode_escape(self):
        valid = json.dumps(VALID_METRICS)
        text = valid[:-1] + r', "\u006dembers": 3}'
        self.assert_validation(text, False)

    def test_invalid_values_in_every_field(self):
        invalid_values = (
            True, False, -1, -(10 ** 100), 0.0, 1.0, 1.5, -0.5,
            '0', '1', '', 'true', None, [], [1], {}, {'count': 1},
        )
        for field in VALID_METRICS:
            for value in invalid_values:
                with self.subTest(field=field, value=value, value_type=type(value)):
                    metrics = dict(VALID_METRICS, peerMessages=0, pending=0)
                    metrics[field] = value
                    self.assert_validation(json.dumps(metrics), False)

    def test_exponents_and_nonstandard_numeric_constants(self):
        valid = json.dumps(VALID_METRICS)
        for literal in ('1e0', '0E+2', '1e999', 'NaN', 'Infinity', '-Infinity'):
            with self.subTest(literal=literal):
                text = valid.replace('"members": 3', '"members": ' + literal)
                self.assert_validation(text, False)


if __name__ == '__main__':
    unittest.main()
