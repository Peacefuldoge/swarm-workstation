import json
import unittest

from tools.metrics_sessions import metrics_sessions

REQUIRED_FIELDS = (
    'members',
    'sessions',
    'messages',
    'peerMessages',
    'pending',
)


def make_data(**overrides):
    data = {
        'members': 4,
        'sessions': 8,
        'messages': 20,
        'peerMessages': 5,
        'pending': 2,
    }
    data.update(overrides)
    return data


def make_payload(**overrides):
    return json.dumps(make_data(**overrides))


class MetricsSessionsValidTests(unittest.TestCase):
    def test_integer_ratio_returns_float(self):
        result = metrics_sessions(make_payload(members=2, sessions=6))
        self.assertEqual(result, 3.0)
        self.assertIs(type(result), float)

    def test_fractional_ratio_returns_float(self):
        result = metrics_sessions(make_payload(members=8, sessions=3))
        self.assertEqual(result, 0.375)
        self.assertIs(type(result), float)

    def test_zero_sessions_with_positive_members_returns_zero_float(self):
        result = metrics_sessions(make_payload(members=5, sessions=0))
        self.assertEqual(result, 0.0)
        self.assertIs(type(result), float)

    def test_zero_members_with_zero_sessions_returns_zero_float(self):
        result = metrics_sessions(make_payload(members=0, sessions=0))
        self.assertEqual(result, 0.0)
        self.assertIs(type(result), float)

    def test_zero_members_with_positive_sessions_returns_zero_float(self):
        result = metrics_sessions(make_payload(members=0, sessions=9))
        self.assertEqual(result, 0.0)
        self.assertIs(type(result), float)

    def test_peer_and_pending_equal_to_messages_are_valid(self):
        result = metrics_sessions(
            make_payload(
                members=2,
                sessions=5,
                messages=2,
                peerMessages=2,
                pending=2,
            )
        )
        self.assertEqual(result, 2.5)
        self.assertIs(type(result), float)


class MetricsSessionsInvalidTests(unittest.TestCase):
    def assert_invalid(self, value):
        with self.assertRaises(ValueError):
            metrics_sessions(value)

    def test_malformed_json_raises_value_error(self):
        for text in ('', '{', 'not json', '[1, 2'):
            with self.subTest(text=text):
                self.assert_invalid(text)

    def test_non_string_input_raises_value_error(self):
        for value in (None, 42, make_data()):
            with self.subTest(value=value):
                self.assert_invalid(value)

    def test_non_object_json_raises_value_error(self):
        for text in ('[]', 'null', 'true', '42'):
            with self.subTest(text=text):
                self.assert_invalid(text)

    def test_missing_required_fields_raise_value_error(self):
        for field in REQUIRED_FIELDS:
            data = make_data()
            del data[field]
            with self.subTest(field=field):
                self.assert_invalid(json.dumps(data))

    def test_extra_field_raises_value_error(self):
        data = make_data()
        data['extra'] = 0
        self.assert_invalid(json.dumps(data))

    def test_duplicate_keys_raise_value_error(self):
        data = make_data()
        for field in REQUIRED_FIELDS:
            text = (
                json.dumps(data)[:-1]
                + ', '
                + json.dumps(field)
                + ': '
                + json.dumps(data[field])
                + '}'
            )
            with self.subTest(field=field):
                self.assert_invalid(text)

    def test_float_values_raise_value_error(self):
        float_values = {
            'members': 4.0,
            'sessions': 8.0,
            'messages': 20.0,
            'peerMessages': 5.0,
            'pending': 2.0,
        }
        for field in REQUIRED_FIELDS:
            with self.subTest(field=field):
                self.assert_invalid(
                    make_payload(**{field: float_values[field]})
                )

    def test_boolean_values_raise_value_error(self):
        base = {
            'members': 1,
            'sessions': 1,
            'messages': 1,
            'peerMessages': 0,
            'pending': 0,
        }
        for field in REQUIRED_FIELDS:
            for value in (True, False):
                data = dict(base)
                data[field] = value
                with self.subTest(field=field, value=value):
                    self.assert_invalid(json.dumps(data))

    def test_negative_values_raise_value_error(self):
        base = {
            'members': 1,
            'sessions': 1,
            'messages': 1,
            'peerMessages': 0,
            'pending': 0,
        }
        for field in REQUIRED_FIELDS:
            data = dict(base)
            data[field] = -1
            with self.subTest(field=field):
                self.assert_invalid(json.dumps(data))

    def test_nan_and_infinity_raise_value_error(self):
        placeholder = json.dumps('__CONSTANT__')
        template = make_payload(sessions='__CONSTANT__')
        for constant in ('NaN', 'Infinity', '-Infinity'):
            text = template.replace(placeholder, constant)
            with self.subTest(constant=constant):
                self.assert_invalid(text)

    def test_peer_messages_greater_than_messages_raises_value_error(self):
        data = make_data(messages=5, peerMessages=6, pending=5)
        self.assert_invalid(json.dumps(data))

    def test_pending_greater_than_messages_raises_value_error(self):
        data = make_data(messages=5, peerMessages=5, pending=6)
        self.assert_invalid(json.dumps(data))


if __name__ == '__main__':
    unittest.main()
