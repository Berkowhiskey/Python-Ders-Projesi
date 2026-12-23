"""Conditional formatting rules for the Browse Data grid (no Qt).

Conditions use the same syntax as the filter row: ``>10``, ``<=5``, ``=x``,
``<>x``, ``10~20``, ``NULL``, ``NOT NULL``, ``''`` and plain text (= contains).
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from typing import Any

from app.core.utils import fold_text

_OPERATORS = (">=", "<=", "<>", "!=", ">", "<", "=")
PRESET_COLORS = ("#ffe08a", "#b7e4c7", "#ffc9c9", "#cfe2ff", "#e5d4ff", "#ffd8a8")


@dataclass
class FormatRule:
    """Colour cells of ``column`` whose value matches ``condition``."""

    column: str
    condition: str
    background: str = PRESET_COLORS[0]
    foreground: str = ""  # empty = keep the normal text colour
    bold: bool = False


def _number(value: Any) -> float | None:
    if isinstance(value, bool):
        return float(value)
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.strip())
        except ValueError:
            return None
    return None


def _compare(value: Any, operand: str) -> int | None:
    """-1 / 0 / 1 comparing ``value`` with ``operand`` (numbers numerically); None if NULL."""
    if value is None or isinstance(value, (bytes, bytearray, memoryview)):
        return None
    left, right = _number(value), _number(operand)
    if left is not None and right is not None:
        return (left > right) - (left < right)
    a, b = str(value), operand
    return (a > b) - (a < b)


def value_matches(value: Any, condition: str) -> bool:
    """True if a cell value satisfies a filter-style condition."""
    expr = condition.strip()
    if not expr:
        return False
    upper = expr.upper()
    if upper in ("NULL", "=NULL", "IS NULL"):
        return value is None
    if upper in ("NOT NULL", "!=NULL", "<>NULL", "IS NOT NULL"):
        return value is not None
    if expr in ("''", "=''"):
        return value == ""
    for op in _OPERATORS:
        if expr.startswith(op):
            operand = expr[len(op):].strip()
            result = _compare(value, operand) if operand else None
            if result is None:
                return False
            return {">=": result >= 0, "<=": result <= 0, "<>": result != 0,
                    "!=": result != 0, ">": result > 0, "<": result < 0, "=": result == 0}[op]
    if "~" in expr:
        low, high = (part.strip() for part in expr.split("~", 1))
        if low and high:
            a, b = _compare(value, low), _compare(value, high)
            return a is not None and b is not None and a >= 0 and b <= 0
    if value is None or isinstance(value, (bytes, bytearray, memoryview)):
        return False
    return fold_text(expr) in fold_text(str(value))


def first_match(rules: Iterable[FormatRule], column: str, value: Any) -> FormatRule | None:
    """The first rule of ``column`` that matches ``value`` (rules are checked in order)."""
    return next((r for r in rules if r.column == column and value_matches(value, r.condition)),
                None)


def rules_to_json(rules: Iterable[FormatRule]) -> str:
    """Serialise rules (for QSettings)."""
    return json.dumps([asdict(r) for r in rules], ensure_ascii=False)


def rules_from_json(text: str | None) -> list[FormatRule]:
    """Parse rules; invalid data gives an empty list."""
    if not text:
        return []
    try:
        return [FormatRule(**item) for item in json.loads(text)]
    except (ValueError, TypeError):
        return []
