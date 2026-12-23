"""Tests for conditional formatting rules."""

from __future__ import annotations

import pytest

from app.core.cond_format import (
    FormatRule,
    first_match,
    rules_from_json,
    rules_to_json,
    value_matches,
)


@pytest.mark.parametrize(("value", "condition", "expected"), [
    (15, ">10", True), (10, ">10", False), (10, ">=10", True), ("9.5", "<10", True),
    (3, "<=3", True), (4, "<>4", False), (4, "!=5", True), (7, "=7", True),
    ("İzmir", "=İzmir", True), ("Ankara", "=İzmir", False),
    (15, "10~20", True), (25, "10~20", False), ("b", "a~c", True),
    (None, "NULL", True), (0, "NULL", False), (None, "NOT NULL", False), ("", "''", True),
    ("Çalışkan Ali", "ÇALIŞ", True), ("İstanbul", "istanbul", True), (None, "abc", False),
    (b"\x00", ">1", False), (None, ">1", False), (5, "", False), (5, ">", False),
    (100, ">9", True),  # numeric, not text comparison
])
def test_value_matches(value, condition, expected):
    assert value_matches(value, condition) is expected


def test_first_match_and_json_round_trip():
    rules = [FormatRule("fiyat", ">1000", "#ffc9c9", bold=True),
             FormatRule("fiyat", ">100"), FormatRule("ad", "kitap", foreground="#0000ff")]
    assert first_match(rules, "fiyat", 2000) is rules[0]
    assert first_match(rules, "fiyat", 500) is rules[1]
    assert first_match(rules, "fiyat", 50) is None
    assert first_match(rules, "stok", 2000) is None
    restored = rules_from_json(rules_to_json(rules))
    assert restored == rules
    assert rules_from_json("{bad") == [] and rules_from_json(None) == []
    assert rules_from_json('[{"x": 1}]') == []
