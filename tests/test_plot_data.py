"""Tests for preparing grid data for the Plot panel."""

from __future__ import annotations

from datetime import datetime

from app.core.plot_data import (
    X_CATEGORY,
    X_DATE,
    X_INDEX,
    X_NUMBER,
    detect_x_kind,
    numeric_columns,
    prepare_plot,
    to_datetime,
    to_number,
)

COLUMNS = ["tarih", "sehir", "adet", "ciro", "not"]
ROWS = [
    ("2024-03-01", "İzmir", 5, "120.5", None),
    ("2024-01-15", "Ankara", 3, 80, "x"),
    ("2024-02-10 10:30:00", "Çorum", None, 99.0, "y"),
]


def test_converters():
    assert to_number(3) == 3.0 and to_number("1e3") == 1000.0 and to_number(" 12 ") == 12.0
    assert to_number(True) == 1.0 and to_number("abc") is None and to_number(None) is None
    assert to_number(float("nan")) is None and to_number(b"1") is None
    assert to_datetime("2024-05-01") == datetime(2024, 5, 1)
    assert to_datetime("2024-05-01 13:45:00").hour == 13
    assert to_datetime("12345678") is None and to_datetime("2024-99-99") is None


def test_numeric_columns_and_kinds():
    assert numeric_columns(ROWS, len(COLUMNS)) == [2, 3]
    assert detect_x_kind([1, "2.5", None]) == X_NUMBER
    assert detect_x_kind(["2024-01-01", "2024-02-01"]) == X_DATE
    assert detect_x_kind(["a", 1]) == X_CATEGORY
    assert detect_x_kind([None]) == X_INDEX


def test_prepare_plot_dates_sorted():
    data = prepare_plot(COLUMNS, ROWS, 0, [2, 3])
    assert data.x_kind == X_DATE and data.x == sorted(data.x)
    adet = data.series[0]
    assert adet.name == "adet" and adet.values == [3.0, None, 5.0]
    assert data.series[1].values == [80.0, 99.0, 120.5]
    assert not data.is_empty


def test_prepare_plot_category_index_and_empty():
    data = prepare_plot(COLUMNS, ROWS, 1, [3])
    assert data.x_kind == X_CATEGORY and data.labels == ["İzmir", "Ankara", "Çorum"]
    assert data.x == [0.0, 1.0, 2.0]  # categories keep their order
    by_row = prepare_plot(COLUMNS, ROWS, None, [2])
    assert by_row.x_kind == X_INDEX and by_row.x == [1.0, 2.0, 3.0] and by_row.x_name == "#"
    assert prepare_plot(COLUMNS, ROWS, 0, [4]).is_empty  # text column -> no numbers
    assert prepare_plot(COLUMNS, [], None, [2]).is_empty
    numeric = prepare_plot(["x", "y"], [(3, 1), (1, 2), (None, 5), (2, "a")], 0, [1])
    assert numeric.x == [1.0, 2.0, 3.0] and numeric.series[0].values == [2.0, None, 1.0]
