'''Unit tests for tools.metrics_prometheus.'''

from __future__ import annotations

import json
import unittest

from tools.metrics_prometheus import metrics_prometheus


VALID_METRICS = {
    'members': 7,
    'sessions': 3,
    'messages': 42,
    'peerMessages': 11,
    'pending': 5,
}

METRIC_NAMES = (
    'swarm_members',
    'swarm_sessions',
    'swarm_messages',
    'swarm_peer_messages',
    'swarm_pending',
)


def make_payload(**overrides: object) -> dict[str, object]:
    data: dict[str, object] = dict(VALID_METRICS)
    data.update(overrides)
    return data


class ValidMetricsTests(unittest.TestCase):
    def assert_exact_metrics(self, result: str, expected: str) -> None:
        self.assertEqual(result, expected)
        self.assertTrue(result.endswith('\n'))
        self.assertFalse(result.endswith('\n\n'))
        self.assertNotIn('\r', result)
        self.assertEqual(result.count('\n'), 5)
        lines = result.splitlines()
        self.assertEqual(len(lines), 5)
        self.assertEqual(
            [line.split(' ', 1)[0] for line in lines],
            list(METRIC_NAMES),
        )
        for line in lines:
            self.assertEqual(line.count(' '), 1)
            name, value = line.split(' ')
            self.assertIn(name, METRIC_NAMES)
            self.assertRegex(value, r'^(0|[1-9][0-9]*)$')

    def test_zero_values(self) -> None:
        data = {name: 0 for name in VALID_METRICS}
        expected = (
            'swarm_members 0\n'
            'swarm_sessions 0\n'
            'swarm_messages 0\n'
            'swarm_peer_messages 0\n'
            'swarm_pending 0\n'
        )
        self.assert_exact_metrics(metrics_prometheus(json.dumps(data)), expected)

    def test_typical_values(self) -> None:
        expected = (
            'swarm_members 7\n'
            'swarm_sessions 3\n'
            'swarm_messages 42\n'
            'swarm_peer_messages 11\n'
            'swarm_pending 5\n'
        )
        self.assert_exact_metrics(
            metrics_prometheus(json.dumps(VALID_METRICS)),
            expected,
        )

    def test_key_order_and_whitespace_do_not_change_output(self) -> None:
        data = {
            'pending': 5,
            'peerMessages': 11,
            'messages': 42,
            'sessions': 3,
            'members': 7,
        }
        text = json.dumps(data, indent=2, separators=(',', ': '))
        expected = (
            'swarm_members 7\n'
            'swarm_sessions 3\n'
            'swarm_messages 42\n'
            'swarm_peer_messages 11\n'
            'swarm_pending 5\n'
        )
        self.assert_exact_metrics(metrics_prometheus(text), expected)

    def test_peer_messages_may_equal_messages(self) -> None:
        data = make_payload(messages=10, peerMessages=10, pending=4)
        expected = (
            'swarm_members 7\n'
            'swarm_sessions 3\n'
            'swarm_messages 10\n'
            'swarm_peer_messages 10\n'
            'swarm_pending 4\n'
        )
        self.assert_exact_metrics(metrics_prometheus(json.dumps(data)), expected)

    def test_pending_may_equal_messages(self) -> None:
        data = make_payload(messages=10, peerMessages=6, pending=10)
        expected = (
            'swarm_members 7\n'
            'swarm_sessions 3\n'
            'swarm_messages 10\n'
            'swarm_peer_messages 6\n'
            'swarm_pending 10\n'
        )
        self.assert_exact_metrics(metrics_prometheus(json.dumps(data)), expected)

    def test_both_bounded_fields_may_equal_messages(self) -> None:
        data = make_payload(messages=12, peerMessages=12, pending=12)
        expected = (
            'swarm_members 7\n'
            'swarm_sessions 3\n'
            'swarm_messages 12\n'
            'swarm_peer_messages 12\n'
            'swarm_pending 12\n'
        )
        self.assert_exact_metrics(metrics_prometheus(json.dumps(data)), expected)

    def test_large_values_are_decimal_integers(self) -> None:
        data = make_payload(
            members=1000000,
            sessions=2000000,
            messages=3000000,
            peerMessages=2500000,
            pending=2999999,
        )
        expected = (
            'swarm_members 1000000\n'
            'swarm_sessions 2000000\n'
            'swarm_messages 3000000\n'
            'swarm_peer_messages 2500000\n'
            'swarm_pending 2999999\n'
        )
        self.assert_exact_metrics(metrics_prometheus(json.dumps(data)), expected)


class InvalidMetricsTests(unittest.TestCase):
    def assert_rejected(self, value: object) -> None:
        with self.assertRaises(ValueError):
            metrics_prometheus(value)  # type: ignore[arg-type]

    def test_invalid_json_syntax(self) -> None:
        cases = (
            '',
            '{',
            '{"members": 7',
            '{"members": 7,}',
            '{"members": 7} trailing',
            '{"members": 7} {"sessions": 3}',
        )
        for text in cases:
            with self.subTest(text=text):
                self.assert_rejected(text)

    def test_non_string_inputs(self) -> None:
        for value in (
            None,
            0,
            1.5,
            True,
            False,
            [],
            {},
            (),
            b'{}',
            bytearray(b'{}'),
        ):
            with self.subTest(value=value):
                self.assert_rejected(value)

    def test_json_value_must_be_object(self) -> None:
        for text in ('[]', '[1, 2]', '123', '"123"', 'null', 'true'):
            with self.subTest(text=text):
                self.assert_rejected(text)

    def test_missing_required_fields(self) -> None:
        for field in VALID_METRICS:
            data = dict(VALID_METRICS)
            del data[field]
            with self.subTest(field=field):
                self.assert_rejected(json.dumps(data))

    def test_extra_field(self) -> None:
        data: dict[str, object] = dict(VALID_METRICS)
        data['extra'] = 0
        self.assert_rejected(json.dumps(data))

    def test_misspelled_field(self) -> None:
        data: dict[str, object] = dict(VALID_METRICS)
        data['peer_messages'] = data.pop('peerMessages')
        self.assert_rejected(json.dumps(data))

    def test_duplicate_keys(self) -> None:
        text = (
            '{"members": 7, "sessions": 3, "messages": 42, '
            '"peerMessages": 11, "pending": 5, "members": 7}'
        )
        self.assert_rejected(text)

    def test_booleans_are_rejected(self) -> None:
        for field in VALID_METRICS:
            for value in (True, False):
                data: dict[str, object] = dict(VALID_METRICS)
                data[field] = value
                with self.subTest(field=field, value=value):
                    self.assert_rejected(json.dumps(data))

    def test_floats_are_rejected(self) -> None:
        for field in VALID_METRICS:
            for value in (0.0, 1.0, 1.5, 42.0):
                data: dict[str, object] = dict(VALID_METRICS)
                data[field] = value
                with self.subTest(field=field, value=value):
                    self.assert_rejected(json.dumps(data))
        exponent_text = (
            '{"members": 1e2, "sessions": 3, "messages": 42, '
            '"peerMessages": 11, "pending": 5}'
        )
        self.assert_rejected(exponent_text)

    def test_negative_integers_are_rejected(self) -> None:
        for field in VALID_METRICS:
            data: dict[str, object] = dict(VALID_METRICS)
            data[field] = -1
            with self.subTest(field=field):
                self.assert_rejected(json.dumps(data))

    def test_peer_messages_greater_than_messages(self) -> None:
        cases = (
            make_payload(messages=0, peerMessages=1, pending=0),
            make_payload(messages=5, peerMessages=6, pending=5),
            make_payload(messages=42, peerMessages=43, pending=5),
        )
        for data in cases:
            with self.subTest(data=data):
                self.assert_rejected(json.dumps(data))

    def test_pending_greater_than_messages(self) -> None:
        cases = (
            make_payload(messages=0, peerMessages=0, pending=1),
            make_payload(messages=5, peerMessages=5, pending=6),
            make_payload(messages=42, peerMessages=11, pending=43),
        )
        for data in cases:
            with self.subTest(data=data):
                self.assert_rejected(json.dumps(data))

    def test_both_bounded_fields_greater_than_messages(self) -> None:
        data = make_payload(messages=5, peerMessages=6, pending=6)
        self.assert_rejected(json.dumps(data))

    def test_wrong_value_types(self) -> None:
        for field in VALID_METRICS:
            for value in ('1', None, [], {}):
                data: dict[str, object] = dict(VALID_METRICS)
                data[field] = value
                with self.subTest(field=field, value=value):
                    self.assert_rejected(json.dumps(data))

    def test_json_constants_are_rejected(self) -> None:
        for constant in ('NaN', 'Infinity', '-Infinity'):
            text = (
                '{"members": ' + constant + ', "sessions": 3, '
                '"messages": 42, "peerMessages": 11, "pending": 5}'
            )
            with self.subTest(constant=constant):
                self.assert_rejected(text)


if __name__ == '__main__':
    unittest.main()
