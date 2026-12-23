"""Tests for JSON / Markdown / HTML export, INSERT generation and JSON import."""

from __future__ import annotations

import json

import pytest

from app.core import formats
from app.core.formats import JsonImportError

COLUMNS = ["id", "ad", "not", "veri"]
ROWS = [(1, "Çağla | Şen", None, b"\x00\x01"), (2, "İsmail\nYılmaz", 3.5, None)]


def test_json_round_trip_with_turkish_and_blob(db, tmp_path):
    path = tmp_path / "out.json"
    assert formats.write_format(path, formats.FORMAT_JSON, COLUMNS, iter(ROWS)) == 2
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data[0]["ad"] == "Çağla | Şen" and data[0]["not"] is None
    assert data[0]["veri"] == "AAE="  # base64
    assert "Çağla" in path.read_text(encoding="utf-8")  # not \\u-escaped
    assert formats.import_json(db, path, "yeni tablo") == 2
    assert db.fetchall('SELECT id, ad, "not" FROM "yeni tablo" ORDER BY id') == [
        (1, "Çağla | Şen", None), (2, "İsmail\nYılmaz", 3.5)]
    types = {r[1]: r[2] for r in db.fetchall("PRAGMA table_info('yeni tablo')")}
    assert types == {"id": "INTEGER", "ad": "TEXT", "not": "REAL", "veri": "TEXT"}
    empty = tmp_path / "empty.json"
    assert formats.write_format(empty, formats.FORMAT_JSON, COLUMNS, []) == 0
    assert json.loads(empty.read_text(encoding="utf-8")) == []


def test_json_import_existing_table_and_shapes(people_db, tmp_path):
    path = tmp_path / "p.json"
    path.write_text(json.dumps({"people": [
        {"name": "Zeynep", "age": 27, "extra": True, "tags": ["a"]},
        {"NAME": "x"} | {"name": "Okan", "age": None},
    ]}), encoding="utf-8")
    assert formats.import_json(people_db, path, "people") == 2
    assert people_db.fetchone("SELECT age FROM people WHERE name = 'Zeynep'") == (27,)
    columns, rows = formats.read_json_records(path)
    assert columns == ["name", "age", "extra", "tags", "NAME"]
    assert rows[0][2] == 1 and rows[0][3] == '["a"]'


@pytest.mark.parametrize("content", ["{bad", "[]", "[1, 2]", '"text"'])
def test_json_import_errors(db, tmp_path, content):
    path = tmp_path / "bad.json"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(JsonImportError):
        formats.import_json(db, path, "t")
    assert "t" not in [r[0] for r in db.fetchall("SELECT name FROM sqlite_master")]


def test_json_import_no_matching_column_rolls_back(people_db, tmp_path):
    path = tmp_path / "x.json"
    path.write_text('[{"foo": 1}]', encoding="utf-8")
    with pytest.raises(JsonImportError):
        formats.import_json(people_db, path, "people")
    assert people_db.fetchone("SELECT COUNT(*) FROM people") == (4,)


def test_markdown_and_html(tmp_path):
    md = formats.to_markdown(COLUMNS, ROWS)
    lines = md.splitlines()
    assert lines[0] == "| id | ad | not | veri |" and lines[1].count("---") == 4
    assert "Çağla \\| Şen" in lines[2] and "BLOB (2 bytes)" in lines[2]
    assert "İsmail<br>Yılmaz" in lines[3] and "NULL" in lines[2]
    path = tmp_path / "t.html"
    assert formats.write_format(path, formats.FORMAT_HTML, ["a<b"], [("<x>",), (None,)],
                                title="Ürünler & Co") == 2
    page = path.read_text(encoding="utf-8")
    assert "<th>a&lt;b</th>" in page and "&lt;x&gt;" in page and 'class="null"' in page
    assert "Ürünler &amp; Co" in page
    with pytest.raises(ValueError):
        formats.write_format(tmp_path / "x", "xml", ["a"], [])


def test_insert_statements_and_export_table(sample_db, tmp_path):
    sql = formats.insert_statements('my "t"', ["a", "b c"], [(1, "O'Neil"), (None, b"\x01")])
    assert sql.splitlines() == [
        "INSERT INTO \"my \"\"t\"\"\" (\"a\", \"b c\") VALUES (1, 'O''Neil');",
        "INSERT INTO \"my \"\"t\"\"\" (\"a\", \"b c\") VALUES (NULL, X'01');",
    ]
    path = tmp_path / "kat.md"
    assert formats.export_table(sample_db, "kategoriler", path, formats.FORMAT_MARKDOWN) == 6
    assert len(path.read_text(encoding="utf-8").splitlines()) == 8
