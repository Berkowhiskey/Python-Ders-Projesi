import pytest

from app.core import browse
from app.core.browse import BrowseQuery, parse_filter


@pytest.mark.parametrize(
    ("expr", "sql", "params"),
    [
        (">10", '"c" > ?', [10]),
        (">= 2.5", '"c" >= ?', [2.5]),
        ("<5", '"c" < ?', [5]),
        ("<=5", '"c" <= ?', [5]),
        ("=abc", '"c" = ?', ["abc"]),
        ("!=3", '"c" <> ?', [3]),
        ("<>x", '"c" <> ?', ["x"]),
        ("abc", '"c" LIKE ?', ["%abc%"]),
        ("a%", '"c" LIKE ?', ["a%"]),
        ("10~20", '"c" BETWEEN ? AND ?', [10, 20]),
        ("=0532", '"c" = ?', ["0532"]),
        (">0.5", '"c" > ?', [0.5]),
        ("NULL", '"c" IS NULL', []),
        ("not null", '"c" IS NOT NULL', []),
        ("=''", "\"c\" = ''", []),
        ("İstanbul", 'pydb_fold("c") LIKE ?', ["%istanbul%"]),
    ],
)
def test_parse_filter(expr, sql, params):
    assert parse_filter("c", expr) == (sql, params)


def test_sort_follows_turkish_alphabet(db):
    db.execute("CREATE TABLE t (ad TEXT, n INTEGER)")
    words = ["Zonguldak", "Çorum", "Denizli", "cz", "Iğdır", "İzmir", "Hatay", "şeker", "su",
             "Öz", "oz", "Ğ", "gz", "Uz", "üç", "Van", None]
    db.executemany("INSERT INTO t VALUES (?, ?)", [(w, i) for i, w in enumerate(words)])
    q = browse.make_browse_query(db, "t")
    assert q.text_columns == {"ad"}
    q.sort = [("ad", "ASC")]
    expected = [None, "cz", "Çorum", "Denizli", "gz", "Ğ", "Hatay", "Iğdır", "İzmir", "oz", "Öz",
                "su", "şeker", "Uz", "üç", "Van", "Zonguldak"]
    assert [r[1] for r in browse.fetch_page(db, q, 0, 50)[1]] == expected
    q.sort = [("ad", "DESC")]
    assert [r[1] for r in browse.fetch_page(db, q, 0, 50)[1]] == expected[::-1]


def test_next_sort():
    assert browse.next_sort([], "a") == [("a", "ASC")]
    assert browse.next_sort([("a", "ASC")], "a") == [("a", "DESC")]
    assert browse.next_sort([("a", "DESC")], "a") == [("a", "ASC")]
    two = browse.next_sort([("a", "ASC")], "b", extend=True)
    assert two == [("a", "ASC"), ("b", "ASC")]
    two = browse.next_sort(two, "b", extend=True)
    assert two == [("a", "ASC"), ("b", "DESC")]
    assert browse.next_sort(two, "b", extend=True) == [("a", "ASC")]
    assert browse.next_sort(two, "a") == [("a", "ASC")]  # a plain click starts over


def test_sorted_pages_never_repeat_rows(db):
    db.execute("CREATE TABLE t (grp TEXT)")
    db.executemany("INSERT INTO t VALUES (?)", [("same",)] * 95)
    q = browse.make_browse_query(db, "t")
    q.sort = [("grp", "DESC")]
    ids = [r[0] for offset in range(0, 95, 10) for r in browse.fetch_page(db, q, offset, 10)[1]]
    assert len(ids) == len(set(ids)) == 95


def test_filter_ignores_case_of_turkish_letters(db):
    db.execute("CREATE TABLE t (a)")
    db.executemany("INSERT INTO t VALUES (?)",
                   [("İstanbul",), ("IĞDIR",), ("Çorum",), ("corum",), (b"istanbul",),
                    (None,), (12,)])
    q = browse.make_browse_query(db, "t")

    def matches(expr):
        q.filters = {"a": expr}
        return [r[1] for r in browse.fetch_page(db, q, 0, 10)[1]]

    for text in ("istanbul", "İSTANBUL", "ISTANBUL", "ist%"):
        assert matches(text) == ["İstanbul"], text
    assert matches("ığdır") == ["IĞDIR"]
    assert matches("ÇOR") == ["Çorum"]
    assert matches("cor") == ["corum"]
    assert matches("12") == [12]


def test_filter_underscore_is_not_a_wildcard(db):
    db.execute("CREATE TABLE t (a TEXT)")
    db.executemany("INSERT INTO t VALUES (?)", [("ali_veli@x.com",), ("aliXveli",), ("c:\\d_e",)])
    q = browse.make_browse_query(db, "t")

    def matches(expr):
        q.filters = {"a": expr}
        return [r[1] for r in browse.fetch_page(db, q, 0, 10)[1]]

    assert matches("ali_veli") == ["ali_veli@x.com"]
    assert matches("ali_%") == ["ali_veli@x.com"]
    assert matches("ali%veli") == ["aliXveli"]
    assert matches(":\\d_") == ["c:\\d_e"]


def test_parse_filter_empty():
    assert parse_filter("c", "   ") is None
    assert parse_filter("c", ">") is None


def test_build_select_with_filters_and_sort():
    q = BrowseQuery("my table", filters={"age": ">30", "name": "a", "x": ""},
                    sort=[("age", "DESC"), ("name", "ASC")])
    select, count, params = browse.build_select(q)
    assert select == ('SELECT rowid AS _rowid_, * FROM "my table" WHERE "age" > ? AND '
                      '"name" LIKE ? ORDER BY "age" DESC, "name" ASC, rowid ASC')
    assert count == 'SELECT COUNT(*) FROM "my table" WHERE "age" > ? AND "name" LIKE ?'
    assert params == [30, "%a%"]


def test_fetch_page_and_count(people_db):
    q = browse.make_browse_query(people_db, "people")
    assert q.with_rowid
    cols, rows = browse.fetch_page(people_db, q, 0, 2)
    assert cols[0] == "_rowid_" and len(rows) == 2
    q.filters = {"age": ">30"}
    q.sort = [("age", "ASC")]
    assert browse.count_rows(people_db, q) == 2
    _cols, rows = browse.fetch_page(people_db, q, 0, 10)
    assert [r[2] for r in rows] == ["Gökhan", "Mehmet"]


def test_make_browse_query_view_and_without_rowid(sample_db, db):
    assert not browse.make_browse_query(sample_db, "musteri_siparis_ozeti").with_rowid
    db.execute("CREATE TABLE w (a TEXT, b INTEGER, PRIMARY KEY (a, b)) WITHOUT ROWID")
    q = browse.make_browse_query(db, "w")
    assert not q.with_rowid and q.key_columns == ["a", "b"]


def test_update_insert_delete_rows(people_db):
    assert browse.update_cell(people_db, "people", {"_rowid_": 1}, "name", "Ayşe Nur") == 1
    assert browse.fetch_row(people_db, "people", {"_rowid_": 1})[2] == "Ayşe Nur"
    new_id = browse.insert_row(people_db, "people")
    row = browse.fetch_row(people_db, "people", {"_rowid_": new_id})
    assert row[2] == "" and row[4] == "İzmir"  # NOT NULL placeholder + default
    assert browse.delete_rows(people_db, "people", [{"_rowid_": 1}, {"_rowid_": new_id}]) == 2
    assert people_db.fetchone("SELECT COUNT(*) FROM people") == (3,)
    people_db.rollback()
    assert people_db.fetchone("SELECT COUNT(*) FROM people") == (4,)


def test_column_named_rowid_does_not_hide_the_row_identity(db):
    db.execute("CREATE TABLE r (RowId TEXT, v TEXT)")
    db.executemany("INSERT INTO r VALUES (?, ?)", [("a", "1"), ("a", "2"), ("a", "3")])
    q = browse.make_browse_query(db, "r")
    assert q.with_rowid and q.rowid_name == "_rowid_"
    q.sort = [("v", "ASC")]
    rows = browse.fetch_page(db, q, 0, 10)[1]
    assert [r[0] for r in rows] == [1, 2, 3]
    assert browse.update_cell(db, "r", {"_rowid_": 2}, "v", "new", q.rowid_name) == 1
    assert browse.fetch_row(db, "r", {"_rowid_": 2}, rowid_name=q.rowid_name) == (2, "a", "new")
    assert browse.delete_rows(db, "r", [{"_rowid_": 1}], q.rowid_name) == 1
    assert db.fetchall("SELECT v FROM r") == [("new",), ("3",)]
    db.execute("CREATE TABLE x (rowid, _rowid_, oid)")
    assert not browse.make_browse_query(db, "x").with_rowid


def test_without_rowid_editing(db):
    db.execute("CREATE TABLE w (a TEXT, b INTEGER, v TEXT, PRIMARY KEY (a, b)) WITHOUT ROWID")
    db.execute("INSERT INTO w VALUES ('x', 1, 'old')")
    browse.update_cell(db, "w", {"a": "x", "b": 1}, "v", "new")
    assert browse.fetch_row(db, "w", {"a": "x", "b": 1}, with_rowid=False) == ("x", 1, "new")
    assert browse.delete_rows(db, "w", [{"a": "x", "b": 1}]) == 1
    with pytest.raises(ValueError):
        browse.delete_rows(db, "w", [{}])
