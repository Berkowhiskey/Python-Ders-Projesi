"""Tests for find/replace, comment toggling and the SQL formatter."""

from __future__ import annotations

from app.core.text_tools import find_all, format_sql, replace_all, toggle_comment


def test_find_all_options():
    text = "SELECT ad, Adres, kadar FROM t WHERE ad = 'ad'"
    assert len(find_all(text, "ad")) == 5
    assert len(find_all(text, "ad", whole_word=True)) == 3
    assert find_all(text, "Ad", case_sensitive=True) == [(11, 13)]
    assert find_all(text, "") == [] and find_all(text, "a.b") == []  # regex chars escaped
    assert find_all("çalışan ÇALIŞAN", "çalışan") == [(0, 7), (8, 15)]


def test_replace_all():
    new, count = replace_all("a.b a.b ab", "a.b", "x")
    assert (new, count) == ("x x ab", 2)
    assert replace_all("id idx ID", "id", "no", whole_word=True) == ("no idx no", 2)
    assert replace_all("abc", "", "x") == ("abc", 0)
    assert replace_all("a", "a", r"\1") == (r"\1", 1)  # replacement is literal


def test_toggle_comment():
    lines = ["  SELECT 1", "", "    FROM t"]
    commented = toggle_comment(lines)
    assert commented == ["  -- SELECT 1", "", "  --   FROM t"]
    assert toggle_comment(commented) == lines
    assert toggle_comment(["--x", "-- y"]) == ["x", "y"]
    assert toggle_comment(["-- a", "b"]) == ["-- -- a", "-- b"]  # mixed -> comment all
    assert toggle_comment(["", " "]) == ["", " "]


def test_format_select():
    sql = ("select m.ad, count(*) as n from musteriler m left join siparisler s "
           "on s.musteri_id=m.id where m.sehir = 'istanbul; and' and s.toplam > -1 "
           "group by m.id order by n desc limit 5")
    assert format_sql(sql) == (
        "SELECT m.ad,\n"
        "    count(*) AS n\n"
        "FROM musteriler m\n"
        "LEFT JOIN siparisler s ON s.musteri_id=m.id\n"
        "WHERE m.sehir = 'istanbul; and'\n"
        "    AND s.toplam > -1\n"
        "GROUP BY m.id\n"
        "ORDER BY n DESC\n"
        "LIMIT 5"
    )


def test_format_keeps_literals_comments_and_statements():
    sql = ('-- başlık\nselect "my col", [x y] from "t" where a in (select b from c);'
           "insert into t values (1, 'x');")
    result = format_sql(sql)
    assert result.splitlines()[0] == "-- başlık"
    assert 'SELECT "my col", [x y]' in result.replace(",\n    ", ", ")
    assert "WHERE a IN (SELECT b FROM c);" in result  # sub-query stays on one line
    assert "INSERT INTO t\nVALUES (1, 'x');" in result
    assert "\n\nINSERT" in result  # blank line between statements


def test_format_create_table_and_idempotence():
    sql = "create table t (id integer primary key, ad text not null, check (length(ad) > 0))"
    expected = ("CREATE TABLE t (\n"
                "    id INTEGER PRIMARY KEY,\n"
                "    ad TEXT NOT NULL,\n"
                "    CHECK (length(ad) > 0)\n"
                ")")
    assert format_sql(sql) == expected
    assert format_sql(expected) == expected
    once = format_sql("select a, b from t where x = 1 or y = 2")
    assert format_sql(once) == once
    assert format_sql("") == "" and format_sql("   ") == ""
