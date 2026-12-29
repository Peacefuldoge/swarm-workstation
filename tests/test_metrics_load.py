'''Unit tests for tools.metrics_load.'''

import unittest

from tools.metrics_load import metrics_load


def _metrics_text(
    members: str = "4",
    sessions: str = "3",
    messages: str = "12",
    peer_messages: str = "5",
    pending: str = "2",
) -> str:
    '''Build a JSON metrics document from raw JSON value tokens.'''
    return (
        '{"members": ' + members
        + ', "sessions": ' + sessions
        + ', "messages": ' + messages
        + ', "peerMessages": ' + peer_messages
        + ', "pending": ' + pending
        + "}"
    )


class MetricsLoadValidTests(unittest.TestCase):
    def _assert_load(self, text: str, expected: float) -> None:
        result = metrics_load(text)
        self.assertIsInstance(result, float)
        self.assertEqual(result, expected)

    def test_integer_ratio(self) -> None:
        self._assert_load(
            '{"members": 4, "sessions": 3, "messages": 12, '
            '"peerMessages": 5, "pending": 2}',
            3.0,
        )

    def test_fractional_ratio(self) -> None:
        self._assert_load(
            '{"members": 8, "sessions": 2, "messages": 10, '
            '"peerMessages": 4, "pending": 1}',
            1.25,
        )

    def test_zero_messages_with_positive_members(self) -> None:
        self._assert_load(
            '{"members": 6, "sessions": 1, "messages": 0, '
            '"peerMessages": 0, "pending": 0}',
            0.0,
        )

    def test_zero_members_with_zero_messages(self) -> None:
        self._assert_load(
            '{"members": 0, "sessions": 0, "messages": 0, '
            '"peerMessages": 0, "pending": 0}',
            0.0,
        )

    def test_zero_members_with_positive_messages(self) -> None:
        self._assert_load(
            '{"members": 0, "sessions": 2, "messages": 9, '
            '"peerMessages": 3, "pending": 1}',
            0.0,
        )

    def test_valid_results_are_floats(self) -> None:
        cases = [
            _metrics_text(),
            _metrics_text(members="3", messages="1", peer_messages="0", pending="0"),
            _metrics_text(
                members="0",
                sessions="0",
                messages="0",
                peer_messages="0",
                pending="0",
            ),
            _metrics_text(
                members="0",
                sessions="1",
                messages="5",
                peer_messages="5",
                pending="5",
            ),
        ]
        for text in cases:
            with self.subTest(text=text):
                self.assertIsInstance(metrics_load(text), float)


class MetricsLoadInvalidTests(unittest.TestCase):
    def _assert_invalid(self, value) -> None:
        with self.assertRaises(ValueError):
            metrics_load(value)

    def test_malformed_json(self) -> None:
        for text in ("", "{", '{"members": 4,}'):
            with self.subTest(text=text):
                self._assert_invalid(text)

    def test_non_string_input(self) -> None:
        valid_object = {
            "members": 4,
            "sessions": 3,
            "messages": 12,
            "peerMessages": 5,
            "pending": 2,
        }
        for value in (None, 5, valid_object, []):
            with self.subTest(value=value):
                self._assert_invalid(value)

    def test_non_object_json(self) -> None:
        for text in ("[]", '"metrics"', "5", "null", "true"):
            with self.subTest(text=text):
                self._assert_invalid(text)

    def test_missing_fields(self) -> None:
        base = {
            "members": 4,
            "sessions": 3,
            "messages": 12,
            "peerMessages": 5,
            "pending": 2,
        }
        for missing in base:
            payload = {
                key: value for key, value in base.items() if key != missing
            }
            text = (
                "{"
                + ", ".join(f'"{key}": {value}' for key, value in payload.items())
                + "}"
            )
            with self.subTest(missing=missing):
                self._assert_invalid(text)

    def test_extra_field(self) -> None:
        self._assert_invalid(
            '{"members": 4, "sessions": 3, "messages": 12, '
            '"peerMessages": 5, "pending": 2, "extra": 1}'
        )

    def test_duplicate_keys(self) -> None:
        cases = [
            '{"members": 4, "members": 4, "sessions": 3, "messages": 12, '
            '"peerMessages": 5, "pending": 2}',
            '{"members": 4, "sessions": 3, "messages": 12, '
            '"peerMessages": 5, "pending": 2, "pending": 1}',
        ]
        for text in cases:
            with self.subTest(text=text):
                self._assert_invalid(text)

    def test_floats(self) -> None:
        cases = {
            "members": _metrics_text(members="4.0"),
            "sessions": _metrics_text(sessions="3.0"),
            "messages": _metrics_text(messages="12.0"),
            "peerMessages": _metrics_text(peer_messages="5.0"),
            "pending": _metrics_text(pending="2.0"),
            "exponent": _metrics_text(members="4e0"),
        }
        for name, text in cases.items():
            with self.subTest(field=name):
                self._assert_invalid(text)

    def test_booleans(self) -> None:
        cases = {
            "members": _metrics_text(members="true"),
            "sessions": _metrics_text(sessions="false"),
            "messages": _metrics_text(messages="true"),
            "peerMessages": _metrics_text(peer_messages="false"),
            "pending": _metrics_text(pending="true"),
        }
        for name, text in cases.items():
            with self.subTest(field=name):
                self._assert_invalid(text)

    def test_negative_integers(self) -> None:
        cases = {
            "members": _metrics_text(members="-1"),
            "sessions": _metrics_text(sessions="-1"),
            "messages": _metrics_text(messages="-1"),
            "peerMessages": _metrics_text(peer_messages="-1"),
            "pending": _metrics_text(pending="-1"),
        }
        for name, text in cases.items():
            with self.subTest(field=name):
                self._assert_invalid(text)

    def test_nan_and_infinity(self) -> None:
        for token in ("NaN", "Infinity", "-Infinity"):
            with self.subTest(token=token):
                self._assert_invalid(_metrics_text(messages=token))

    def test_peer_messages_exceeds_messages(self) -> None:
        self._assert_invalid(
            _metrics_text(messages="12", peer_messages="13")
        )

    def test_pending_exceeds_messages(self) -> None:
        self._assert_invalid(_metrics_text(messages="12", pending="13"))


if __name__ == "__main__":
    unittest.main()
