"""Unit tests for tools.metrics_html."""

from __future__ import annotations

from html.parser import HTMLParser
import json
import os
import sys
import unittest
from typing import Any

try:
    from tools.metrics_html import metrics_html
except ModuleNotFoundError:
    _REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if _REPO_ROOT not in sys.path:
        sys.path.insert(0, _REPO_ROOT)
    from tools.metrics_html import metrics_html

REQUIRED_FIELDS: frozenset[str] = frozenset(
    {
        "members",
        "sessions",
        "messages",
        "peerMessages",
        "pending",
    }
)


class _MetricsTableParser(HTMLParser):
    """Parse HTML semantically to extract table structure and check disallowed markup."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tags_seen: set[str] = set()
        self.forbidden_tags: list[str] = []
        self.style_attr_tags: list[str] = []
        self.table_count: int = 0
        self.rows: list[list[tuple[str, str]]] = []
        self.unbalanced: bool = False
        self._table_depth: int = 0
        self._in_row: bool = False
        self._current_row: list[tuple[str, str]] | None = None
        self._current_cell_tag: str | None = None
        self._current_cell_parts: list[str] = []

    def _record_element(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        lower_tag = tag.lower()
        self.tags_seen.add(lower_tag)
        if lower_tag in ("script", "style"):
            self.forbidden_tags.append(lower_tag)
        for attr_name, _ in attrs:
            if attr_name.lower() == "style":
                self.style_attr_tags.append(lower_tag)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        lower_tag = tag.lower()
        self._record_element(lower_tag, attrs)
        if lower_tag == "table":
            self._table_depth += 1
            if self._table_depth == 1:
                self.table_count += 1
        elif lower_tag == "tr":
            if self._table_depth != 1 or self._in_row:
                self.unbalanced = True
            else:
                self._in_row = True
                self._current_row = []
        elif lower_tag in ("th", "td"):
            if (
                self._table_depth != 1
                or not self._in_row
                or self._current_cell_tag is not None
            ):
                self.unbalanced = True
            else:
                self._current_cell_tag = lower_tag
                self._current_cell_parts = []

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        lower_tag = tag.lower()
        self._record_element(lower_tag, attrs)
        if lower_tag in ("table", "tr", "th", "td"):
            if (
                lower_tag in ("th", "td")
                and self._table_depth == 1
                and self._in_row
                and self._current_row is not None
                and self._current_cell_tag is None
            ):
                self._current_row.append((lower_tag, ""))
            else:
                self.unbalanced = True

    def handle_data(self, data: str) -> None:
        if self._current_cell_tag is not None:
            self._current_cell_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        lower_tag = tag.lower()
        if lower_tag in ("th", "td"):
            if (
                self._table_depth != 1
                or not self._in_row
                or self._current_cell_tag != lower_tag
                or self._current_row is None
            ):
                self.unbalanced = True
            else:
                text = "".join(self._current_cell_parts).strip()
                self._current_row.append((lower_tag, text))
            self._current_cell_tag = None
            self._current_cell_parts = []
        elif lower_tag == "tr":
            if (
                self._table_depth != 1
                or not self._in_row
                or self._current_row is None
                or self._current_cell_tag is not None
            ):
                self.unbalanced = True
            else:
                self.rows.append(self._current_row)
            self._in_row = False
            self._current_row = None
        elif lower_tag == "table":
            if self._table_depth <= 0 or self._in_row:
                self.unbalanced = True
            else:
                self._table_depth -= 1

    def is_balanced(self) -> bool:
        return (
            not self.unbalanced
            and self._table_depth == 0
            and not self._in_row
            and self._current_cell_tag is None
        )


class TestMetricsHtml(unittest.TestCase):
    """Tests for metrics_html valid rendering and ValueError validation."""

    def _assert_valid_metrics_html(self, html: str, expected: dict[str, int]) -> None:
        self.assertIsInstance(html, str)
        self.assertTrue(html.strip())

        parser = _MetricsTableParser()
        parser.feed(html)
        parser.close()

        self.assertTrue(parser.is_balanced(), f"Unbalanced table markup: {html!r}")
        self.assertEqual(parser.table_count, 1, f"Expected exactly 1 table: {html!r}")
        self.assertTrue(
            {"table", "tr", "th", "td"}.issubset(parser.tags_seen),
            f"Missing required table tags; seen={parser.tags_seen}",
        )
        self.assertEqual(
            parser.forbidden_tags,
            [],
            f"Disallowed script/style tags found: {parser.forbidden_tags}",
        )
        self.assertEqual(
            parser.style_attr_tags,
            [],
            f"Disallowed style attribute found on tags: {parser.style_attr_tags}",
        )

        mapping = self._extract_mapping(parser.rows)
        self.assertEqual(set(mapping.keys()), REQUIRED_FIELDS)
        self.assertEqual(mapping, {k: str(v) for k, v in expected.items()})

    def _extract_mapping(self, rows: list[list[tuple[str, str]]]) -> dict[str, str]:
        if (
            len(rows) == 2
            and rows[0]
            and len(rows[0]) == len(rows[1])
            and all(tag == "th" for tag, _ in rows[0])
            and all(tag == "td" for tag, _ in rows[1])
        ):
            headers = [text for _, text in rows[0]]
            values = [text for _, text in rows[1]]
            self.assertEqual(
                len(headers),
                len(set(headers)),
                f"Duplicate header fields in table: {headers}",
            )
            return dict(zip(headers, values))

        data_rows = rows
        if (
            rows
            and len(rows[0]) == 2
            and all(tag == "th" for tag, _ in rows[0])
            and len(rows) > 1
        ):
            data_rows = rows[1:]

        if data_rows and all(
            len(row) == 2 and row[0][0] == "th" and row[1][0] == "td"
            for row in data_rows
        ):
            keys = [row[0][1] for row in data_rows]
            self.assertEqual(
                len(keys),
                len(set(keys)),
                f"Duplicate row fields in table: {keys}",
            )
            return {row[0][1]: row[1][1] for row in data_rows}

        self.fail(f"Unexpected HTML table layout: {rows!r}")

    def test_valid_metrics_table(self) -> None:
        expected = {
            "members": 4,
            "sessions": 2,
            "messages": 15,
            "peerMessages": 6,
            "pending": 3,
        }
        html = metrics_html(json.dumps(expected))
        self._assert_valid_metrics_html(html, expected)

    def test_valid_metrics_different_key_orders(self) -> None:
        orders = [
            [
                ("pending", 3),
                ("peerMessages", 6),
                ("messages", 15),
                ("sessions", 2),
                ("members", 4),
            ],
            [
                ("messages", 12),
                ("members", 1),
                ("pending", 4),
                ("sessions", 9),
                ("peerMessages", 7),
            ],
            [
                ("sessions", 8),
                ("peerMessages", 5),
                ("members", 2),
                ("pending", 1),
                ("messages", 11),
            ],
        ]
        for pairs in orders:
            expected = dict(pairs)
            payload = "{" + ", ".join(f'"{k}": {v}' for k, v in pairs) + "}"
            with self.subTest(key_order=[k for k, _ in pairs]):
                html = metrics_html(payload)
                self._assert_valid_metrics_html(html, expected)

    def test_valid_metrics_zero_values(self) -> None:
        cases = [
            {
                "members": 0,
                "sessions": 0,
                "messages": 0,
                "peerMessages": 0,
                "pending": 0,
            },
            {
                "members": 5,
                "sessions": 0,
                "messages": 4,
                "peerMessages": 0,
                "pending": 0,
            },
        ]
        for expected in cases:
            with self.subTest(expected=expected):
                html = metrics_html(json.dumps(expected))
                self._assert_valid_metrics_html(html, expected)

    def test_valid_metrics_boundaries_large_and_whitespace(self) -> None:
        cases = [
            {
                "members": 2,
                "sessions": 1,
                "messages": 10,
                "peerMessages": 10,
                "pending": 10,
            },
            {
                "members": 1000000000000,
                "sessions": 500000000000,
                "messages": 999999999999,
                "peerMessages": 123456789012,
                "pending": 98765432109,
            },
        ]
        for expected in cases:
            raw = " \n\t" + json.dumps(expected, indent=2) + "\r\n "
            with self.subTest(expected=expected):
                html = metrics_html(raw)
                self._assert_valid_metrics_html(html, expected)

    def test_non_string_inputs_raise_value_error(self) -> None:
        invalid_inputs: list[Any] = [
            None,
            0,
            42,
            3.14,
            True,
            False,
            b'{"members":1,"sessions":1,"messages":1,"peerMessages":0,"pending":0}',
            {
                "members": 1,
                "sessions": 1,
                "messages": 1,
                "peerMessages": 0,
                "pending": 0,
            },
            [],
            object(),
        ]
        for bad_input in invalid_inputs:
            with self.subTest(bad_input=bad_input):
                with self.assertRaises(ValueError):
                    metrics_html(bad_input)

    def test_invalid_json_and_non_object_raise_value_error(self) -> None:
        cases = [
            "",
            "   \n\t ",
            "{",
            "{invalid}",
            '{"members": 1, "sessions": 1, "messages": 1, "peerMessages": 0, "pending": 0,}',
            "{'members': 1, 'sessions': 1, 'messages': 1, 'peerMessages': 0, 'pending': 0}",
            "[]",
            "123",
            '"metrics"',
            "true",
            "null",
        ]
        for payload in cases:
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    metrics_html(payload)

    def test_duplicate_keys_raise_value_error(self) -> None:
        cases = [
            '{"members": 1, "members": 2, "sessions": 1, "messages": 2, "peerMessages": 1, "pending": 0}',
            '{"members": 1, "sessions": 1, "messages": 2, "peerMessages": 1, "pending": 0, "pending": 0}',
        ]
        for payload in cases:
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    metrics_html(payload)

    def test_float_values_and_json_constants_raise_value_error(self) -> None:
        cases = [
            '{"members": 1.0, "sessions": 1, "messages": 2, "peerMessages": 1, "pending": 0}',
            '{"members": 1, "sessions": 2.5, "messages": 2, "peerMessages": 1, "pending": 0}',
            '{"members": 1, "sessions": 1, "messages": 1e2, "peerMessages": 1, "pending": 0}',
            '{"members": 1, "sessions": 1, "messages": 2, "peerMessages": 0.0, "pending": 0}',
            '{"members": NaN, "sessions": 1, "messages": 2, "peerMessages": 1, "pending": 0}',
            '{"members": Infinity, "sessions": 1, "messages": 2, "peerMessages": 1, "pending": 0}',
            '{"members": -Infinity, "sessions": 1, "messages": 2, "peerMessages": 1, "pending": 0}',
        ]
        for payload in cases:
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    metrics_html(payload)

    def test_missing_or_extra_fields_raise_value_error(self) -> None:
        base = {
            "members": 2,
            "sessions": 1,
            "messages": 5,
            "peerMessages": 2,
            "pending": 1,
        }
        cases: list[dict[str, Any]] = [{}]
        for field in REQUIRED_FIELDS:
            missing = dict(base)
            del missing[field]
            cases.append(missing)

        extra = dict(base)
        extra["extra"] = 0
        cases.append(extra)

        wrong_case = dict(base)
        del wrong_case["peerMessages"]
        wrong_case["peermessages"] = 2
        cases.append(wrong_case)

        for payload_dict in cases:
            with self.subTest(payload_dict=payload_dict):
                with self.assertRaises(ValueError):
                    metrics_html(json.dumps(payload_dict))

    def test_negative_values_raise_value_error(self) -> None:
        base = {
            "members": 2,
            "sessions": 1,
            "messages": 5,
            "peerMessages": 2,
            "pending": 1,
        }
        for field in REQUIRED_FIELDS:
            data = dict(base)
            data[field] = -1
            with self.subTest(field=field):
                with self.assertRaises(ValueError):
                    metrics_html(json.dumps(data))

    def test_bool_and_non_integer_values_raise_value_error(self) -> None:
        base: dict[str, Any] = {
            "members": 2,
            "sessions": 1,
            "messages": 5,
            "peerMessages": 1,
            "pending": 1,
        }
        for field in REQUIRED_FIELDS:
            for bad_value in (True, False, "1", None, [], {}):
                data = dict(base)
                data[field] = bad_value
                with self.subTest(field=field, bad_value=bad_value):
                    with self.assertRaises(ValueError):
                        metrics_html(json.dumps(data))

    def test_counts_exceeding_messages_raise_value_error(self) -> None:
        cases = [
            {
                "members": 2,
                "sessions": 1,
                "messages": 5,
                "peerMessages": 6,
                "pending": 0,
            },
            {
                "members": 2,
                "sessions": 1,
                "messages": 5,
                "peerMessages": 0,
                "pending": 6,
            },
            {
                "members": 2,
                "sessions": 1,
                "messages": 5,
                "peerMessages": 6,
                "pending": 7,
            },
            {
                "members": 1,
                "sessions": 1,
                "messages": 0,
                "peerMessages": 1,
                "pending": 0,
            },
            {
                "members": 1,
                "sessions": 1,
                "messages": 0,
                "peerMessages": 0,
                "pending": 1,
            },
        ]
        for data in cases:
            with self.subTest(data=data):
                with self.assertRaises(ValueError):
                    metrics_html(json.dumps(data))


if __name__ == "__main__":
    unittest.main()
