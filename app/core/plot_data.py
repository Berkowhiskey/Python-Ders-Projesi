"""Prepare grid data for the Plot panel (no matplotlib / Qt here)."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any

X_INDEX, X_NUMBER, X_DATE, X_CATEGORY = "index", "number", "date", "category"


@dataclass
class Series:
    """One Y column: values aligned with ``PlotData.x`` (None = missing)."""

    name: str
    values: list[float | None] = field(default_factory=list)


@dataclass
class PlotData:
    """X values (numbers, datetimes or category positions) and the Y series."""

    x: list[Any] = field(default_factory=list)
    x_kind: str = X_INDEX
    x_name: str = ""
    labels: list[str] = field(default_factory=list)  # category names for X_CATEGORY
    series: list[Series] = field(default_factory=list)

    @property
    def is_empty(self) -> bool:
        """True if there is nothing to draw."""
        return not self.x or not any(v is not None for s in self.series for v in s.values)


def to_number(value: Any) -> float | None:
    """Numeric value of a cell (numbers and numeric text); None otherwise."""
    if isinstance(value, bool):
        return float(value)
    if isinstance(value, (int, float)):
        return float(value) if math.isfinite(value) else None
    if isinstance(value, str):
        try:
            number = float(value.strip().replace(" ", ""))
        except ValueError:
            return None
        return number if math.isfinite(number) else None
    return None


def to_datetime(value: Any) -> datetime | None:
    """Parse ISO dates such as ``2024-05-01`` or ``2024-05-01 13:45:00``."""
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day)
    if isinstance(value, str) and len(value) >= 8 and value[:4].isdigit() and "-" in value:
        try:
            return datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
    return None


def numeric_columns(rows: Sequence[Sequence[Any]], width: int, sample: int = 200) -> list[int]:
    """Indexes of columns whose non-NULL sample values are all numeric."""
    result = []
    for col in range(width):
        values = [r[col] for r in rows[:sample] if r[col] is not None]
        if values and all(to_number(v) is not None for v in values):
            result.append(col)
    return result


def detect_x_kind(values: Sequence[Any]) -> str:
    """How an X column should be plotted: number, date or category."""
    present = [v for v in values if v is not None]
    if not present:
        return X_INDEX
    if all(to_number(v) is not None for v in present):
        return X_NUMBER
    if all(to_datetime(v) is not None for v in present):
        return X_DATE
    return X_CATEGORY


def prepare_plot(columns: Sequence[str], rows: Sequence[Sequence[Any]], x_column: int | None,
                 y_columns: Sequence[int], sort_x: bool = True) -> PlotData:
    """Build :class:`PlotData`; ``x_column`` None uses the row number.

    Rows whose X value is missing (or unparsable) are skipped. Numeric and date X
    values are sorted so that line charts are drawn left to right.
    """
    data = PlotData(x_name=columns[x_column] if x_column is not None else "#")
    if x_column is None:
        data.x_kind = X_INDEX
        keyed = [(float(i + 1), row) for i, row in enumerate(rows)]
    else:
        kind = detect_x_kind([r[x_column] for r in rows])
        data.x_kind = kind
        if kind == X_NUMBER:
            keyed = [(to_number(r[x_column]), r) for r in rows if r[x_column] is not None]
        elif kind == X_DATE:
            keyed = [(to_datetime(r[x_column]), r) for r in rows if r[x_column] is not None]
        elif kind == X_CATEGORY:
            keyed = [(str(r[x_column]), r) for r in rows if r[x_column] is not None]
        else:
            keyed = []
        if sort_x and kind in (X_NUMBER, X_DATE):
            keyed.sort(key=lambda pair: pair[0])
    if data.x_kind == X_CATEGORY:
        data.labels = [str(k) for k, _row in keyed]
        data.x = [float(i) for i in range(len(keyed))]
    else:
        data.x = [k for k, _row in keyed]
    for col in y_columns:
        data.series.append(Series(columns[col], [to_number(row[col]) for _k, row in keyed]))
    return data
