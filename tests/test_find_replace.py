import sqlite3

import pytest

from app.core import browse
from app.core.find_replace import apply_replace, compile_search, find_cell, matches, plan_replace

COLUMNS = ["id", "name", "age", "city"]


def test_compile_search_turkish_and_literal():
    assert matches(compile_search("istanbul"), "İSTANBUL")
    assert matches(compile_search("IĞDIR"), "ığdır")
    assert not matches(compile_search("istanbul", case_sensitive=True), "İstanbul")
    assert not matches(compile_search("a.c"), "abc")
    assert matches(compile_search("5"), 45) and not matches(compile_search("N"), None)
    assert not matches(compile_search("a"), b"a")


def test_find_cell_order_and_wrap(people_db):
    q = browse.make_browse_query(people_db, "people")
    pattern = compile_search("e")  # Ayşe, Mehmet
    cols = [0, 1, 2, 3]
    assert find_cell(people_db, q, cols, pattern, (0, -1)) == (0, 1)
    assert find_cell(people_db, q, cols, pattern, (0, 1)) == (1, 1)
    assert find_cell(people_db, q, cols, pattern, (1, 1)) == (0, 1)  # wraps to the start
    assert find_cell(people_db, q, cols, pattern, (1, 1), backward=True) == (0, 1)
    assert find_cell(people_db, q, cols, pattern, (0, 1), backward=True) == (1, 1)
    assert find_cell(people_db, q, [2], pattern, (0, -1)) is None
    q.sort = [("name", "DESC")]  # Mehmet, Gökhan, Çağla, Ayşe
    assert find_cell(people_db, q, cols, pattern, (0, 1)) == (3, 1)


def test_replace_respects_filter_types_and_columns(people_db):
    q = browse.make_browse_query(people_db, "people")
    q.filters = {"age": ">25"}
    plan = plan_replace(people_db, q, COLUMNS, [1, 2, 3], compile_search("İ"), "I")
    assert plan.cells == 2 and not people_db.in_transaction  # nothing written yet
    assert apply_replace(people_db, plan) == 2
    assert people_db.fetchone("SELECT city FROM people WHERE id = 1") == ("Istanbul",)
    q.filters = {}
    plan = plan_replace(people_db, q, COLUMNS, [2], compile_search("3"), "4")
    apply_replace(people_db, plan)
    assert people_db.fetchall("SELECT age, typeof(age) FROM people ORDER BY id") == [
        (40, "integer"), (45, "integer"), (22, "integer"), (48, "integer")]
    people_db.rollback()
    assert people_db.fetchone("SELECT city FROM people WHERE id = 1") == ("İstanbul",)


def test_failed_replace_changes_nothing(people_db):
    people_db.execute("CREATE UNIQUE INDEX u ON people (name)")
    people_db.commit()
    q = browse.make_browse_query(people_db, "people")
    people_db.execute("UPDATE people SET name = 'Ayşe2' WHERE id = 2")
    plan = plan_replace(people_db, q, COLUMNS, [1], compile_search("2"), "")
    with pytest.raises(sqlite3.IntegrityError):
        apply_replace(people_db, plan)
    assert people_db.fetchone("SELECT name FROM people WHERE id = 2") == ("Ayşe2",)


def test_replace_in_primary_key_without_rowid(db):
    db.execute("CREATE TABLE w (a TEXT, b INTEGER, v TEXT, PRIMARY KEY (a, b)) WITHOUT ROWID")
    db.executemany("INSERT INTO w VALUES (?, ?, ?)", [("x", 1, "x"), ("x", 2, "y"), ("z", 1, "x")])
    q = browse.make_browse_query(db, "w")
    plan = plan_replace(db, q, ["a", "b", "v"], [0, 1, 2], compile_search("x"), "k")
    assert plan.cells == 4 and apply_replace(db, plan) == 4
    assert db.fetchall("SELECT * FROM w") == [("k", 1, "k"), ("k", 2, "y"), ("z", 1, "k")]
