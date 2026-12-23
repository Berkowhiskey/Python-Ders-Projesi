"""Tests for SQL auto-completion logic."""

from __future__ import annotations

from app.core.completion import (
    KIND_COLUMN,
    KIND_FUNCTION,
    KIND_KEYWORD,
    KIND_TABLE,
    KIND_VIEW,
    extract_aliases,
    get_completions,
    identifier_text,
    needs_quoting,
    unquote,
)

SCHEMA = {
    "musteriler": ["id", "ad", "soyad", "sehir"],
    "siparisler": ["id", "musteri_id", "tarih", "toplam"],
    "my table": ["a b", "select", "çeşit"],
    "ozet": ["ad", "adet"],
}


def texts(completion):
    return [i.text for i in completion.items]


def test_quoting_helpers():
    assert unquote('"a""b"') == 'a"b' and unquote("[x y]") == "x y" and unquote("`q`") == "q"
    assert unquote("plain") == "plain"
    assert not needs_quoting("çalışanlar") and not needs_quoting("_x1")
    assert needs_quoting("my table") and needs_quoting("1abc") and needs_quoting("order")
    assert identifier_text("my table") == '"my table"' and identifier_text("ad") == "ad"


def test_extract_aliases():
    sql = ('SELECT m.ad, s.toplam FROM musteriler AS m JOIN siparisler s ON s.musteri_id = m.id '
           'LEFT JOIN "my table" t2 WHERE x')
    aliases = extract_aliases(sql, SCHEMA)
    assert aliases["m"] == "musteriler" and aliases["s"] == "siparisler"
    assert aliases["t2"] == "my table" and aliases["musteriler"] == "musteriler"
    # keywords are not aliases; unknown names are ignored
    assert "where" not in extract_aliases("SELECT * FROM ozet WHERE ad = 1", SCHEMA)
    assert extract_aliases("SELECT a, b FROM nope", SCHEMA) == {}
    assert extract_aliases("FROM musteriler, siparisler x", SCHEMA)["x"] == "siparisler"


def test_qualified_column_completion():
    stmt = "SELECT m. FROM musteriler m"
    result = get_completions("SELECT m.", stmt, SCHEMA)
    assert result.qualifier == "m" and texts(result) == ["id", "ad", "soyad", "sehir"]
    assert texts(get_completions("SELECT m.s", stmt, SCHEMA)) == ["soyad", "sehir"]
    assert texts(get_completions("SELECT siparisler.mu", "", SCHEMA)) == ["musteri_id"]
    quoted = get_completions('SELECT "my table".', "", SCHEMA)
    assert [i.insert for i in quoted.items] == ['"a b"', '"select"', "çeşit"]
    assert get_completions("SELECT nobody.", "", SCHEMA).items == []


def test_unqualified_completion_order_and_case():
    stmt = "SELECT to FROM siparisler"
    result = get_completions("SELECT to", stmt, SCHEMA, views=["ozet"])
    kinds = [i.kind for i in result.items]
    assert result.items[0].text == "toplam" and result.items[0].kind == KIND_COLUMN
    assert KIND_KEYWORD in kinds  # TO
    sel = get_completions("sel", "", SCHEMA)
    assert sel.items[0].insert == "select" and sel.items[0].kind == KIND_KEYWORD
    assert get_completions("SEL", "", SCHEMA).items[0].insert == "SELECT"
    func = next(i for i in get_completions("cou", "", SCHEMA).items if i.kind == KIND_FUNCTION)
    assert func.insert == "count("
    tables = get_completions("oz", "", SCHEMA, views=["ozet"]).items
    assert tables[0].text == "ozet" and tables[0].kind == KIND_VIEW
    assert get_completions("mus", "", SCHEMA).items[0].kind == KIND_TABLE


def test_completion_edge_cases():
    assert get_completions("SELECT ", "", SCHEMA).items == []  # nothing typed
    assert get_completions("SELECT ", "", SCHEMA, min_prefix=0).items  # Ctrl+Space
    assert get_completions("SELECT ozet", "", SCHEMA).items == []  # already complete
    assert texts(get_completions("x ÇEŞ", "", SCHEMA)) == ["çeşit"]  # Turkish, case-insensitive
