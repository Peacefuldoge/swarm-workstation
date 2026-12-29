import json
import unittest

from tools.metrics_pending import metrics_pending


FIELDS = ("members", "sessions", "messages", "peerMessages", "pending")


def make_data(**overrides):
    data = {
        "members": 2,
        "sessions": 3,
        "messages": 5,
        "peerMessages": 1,
        "pending": 0,
    }
    data.update(overrides)
    return data


class MetricsPendingTests(unittest.TestCase):
    def test_pending_zero_returns_false_bool(self):
        result = metrics_pending(json.dumps(make_data(pending=0)))
        self.assertIs(result, False)
        self.assertIs(type(result), bool)

    def test_pending_one_returns_true_bool(self):
        result = metrics_pending(json.dumps(make_data(pending=1)))
        self.assertIs(result, True)
        self.assertIs(type(result), bool)

    def test_pending_equal_to_messages_returns_true_bool(self):
        result = metrics_pending(
            json.dumps(make_data(messages=4, peerMessages=4, pending=4))
        )
        self.assertIs(result, True)
        self.assertIs(type(result), bool)

    def test_zero_metrics_returns_false_bool(self):
        result = metrics_pending(
            json.dumps(
                make_data(
                    members=0,
                    sessions=0,
                    messages=0,
                    peerMessages=0,
                    pending=0,
                )
            )
        )
        self.assertIs(result, False)
        self.assertIs(type(result), bool)

    def test_zero_pending_with_messages_returns_false_bool(self):
        result = metrics_pending(json.dumps(make_data(messages=9, pending=0)))
        self.assertIs(result, False)
        self.assertIs(type(result), bool)

    def test_non_string_inputs_raise_value_error(self):
        for value in (None, 3, {"pending": 1}, ["pending"], True):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    metrics_pending(value)

    def test_malformed_and_non_object_json_raise_value_error(self):
        invalid_texts = {
            "empty": "",
            "malformed": "not json",
            "truncated": "{",
            "top-level array": "[]",
            "top-level string": json.dumps("metrics"),
            "top-level number": "42",
            "top-level null": "null",
        }
        for name, text in invalid_texts.items():
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    metrics_pending(text)

    def test_missing_and_extra_fields_raise_value_error(self):
        base = make_data()
        for field in FIELDS:
            data = dict(base)
            del data[field]
            with self.subTest(missing=field):
                with self.assertRaises(ValueError):
                    metrics_pending(json.dumps(data))

        data = dict(base)
        data["extra"] = 0
        with self.assertRaises(ValueError):
            metrics_pending(json.dumps(data))

    def test_duplicate_keys_raise_value_error(self):
        duplicate = json.dumps(make_data())[:-1] + ', "pending": 1}'
        with self.assertRaises(ValueError):
            metrics_pending(duplicate)

    def test_float_values_raise_value_error(self):
        for field in FIELDS:
            with self.subTest(field=field):
                with self.assertRaises(ValueError):
                    metrics_pending(json.dumps(make_data(**{field: 1.5})))

    def test_boolean_values_raise_value_error(self):
        for field in FIELDS:
            for value in (True, False):
                with self.subTest(field=field, value=value):
                    with self.assertRaises(ValueError):
                        metrics_pending(json.dumps(make_data(**{field: value})))

    def test_negative_integer_values_raise_value_error(self):
        for field in FIELDS:
            with self.subTest(field=field):
                with self.assertRaises(ValueError):
                    metrics_pending(json.dumps(make_data(**{field: -1})))

    def test_non_finite_constants_raise_value_error(self):
        for constant in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(constant=constant):
                with self.assertRaises(ValueError):
                    metrics_pending(
                        json.dumps(make_data(pending=constant))
                    )

    def test_counts_exceeding_messages_raise_value_error(self):
        cases = {
            "peerMessages greater": make_data(
                messages=2, peerMessages=3, pending=0
            ),
            "pending greater": make_data(
                messages=2, peerMessages=1, pending=3
            ),
            "peerMessages greater with zero messages": make_data(
                members=0,
                sessions=0,
                messages=0,
                peerMessages=1,
                pending=0,
            ),
            "pending greater with zero messages": make_data(
                members=0,
                sessions=0,
                messages=0,
                peerMessages=0,
                pending=1,
            ),
        }
        for name, data in cases.items():
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    metrics_pending(json.dumps(data))


if __name__ == "__main__":
    unittest.main()
