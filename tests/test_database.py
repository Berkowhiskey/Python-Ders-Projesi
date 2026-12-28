import sqlite3

import pytest

from app.core.database import SOURCE_USER, DatabaseManager, NoDatabaseError


def test_open_missing_file_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        DatabaseManager().open(tmp_path / "missing.db")


def test_open_non_sqlite_file_raises(tmp_path):
    bad = tmp_path / "bad.db"
    bad.write_bytes(b"this is not a database at all, definitely not" * 10)
    with pytest.raises(sqlite3.DatabaseError):
        DatabaseManager().open(bad)


def test_create_open_close(tmp_path):
    db = DatabaseManager()
    assert not db.is_open
    db.create(tmp_path / "x.db")
    assert db.is_open and db.path.name == "x.db"
    db.close()
    assert not db.is_open and db.path is None
    with pytest.raises(NoDatabaseError):
        db.execute("SELECT 1")


def test_write_changes_commits(tmp_path):
    db = DatabaseManager()
    db.create(tmp_path / "w.db")
    db.execute("CREATE TABLE t (a)")
    assert db.in_transaction
    db.execute("INSERT INTO t VALUES (1)")
    db.commit()
    assert not db.in_transaction
    db.close()
    db.open(tmp_path / "w.db")
    assert db.fetchall("SELECT a FROM t") == [(1,)]


def test_revert_changes_rolls_back(people_db):
    people_db.execute("DELETE FROM people")
    people_db.execute("CREATE TABLE extra (x)")
    assert people_db.in_transaction
    people_db.rollback()
    assert not people_db.in_transaction
    assert people_db.fetchone("SELECT COUNT(*) FROM people") == (4,)
    assert people_db.fetchone("SELECT name FROM sqlite_master WHERE name='extra'") is None


def test_select_does_not_start_transaction(people_db):
    people_db.fetchall("SELECT * FROM people")
    assert not people_db.in_transaction


def test_user_written_begin_commit_keeps_state_correct(people_db):
    people_db.execute("BEGIN", source=SOURCE_USER)
    people_db.execute("UPDATE people SET age = 1", source=SOURCE_USER)
    assert people_db.in_transaction
    people_db.execute("COMMIT", source=SOURCE_USER)
    assert not people_db.in_transaction


def test_close_discards_uncommitted(tmp_path):
    db = DatabaseManager()
    db.create(tmp_path / "c.db")
    db.execute("CREATE TABLE t (a)")
    db.commit()
    db.execute("INSERT INTO t VALUES (1)")
    db.close()
    db.open(tmp_path / "c.db")
    assert db.fetchall("SELECT * FROM t") == []


def test_logging_and_listeners(db):
    entries, schema_calls, state_calls = [], [], []
    db.add_log_listener(entries.append)
    db.add_schema_listener(lambda: schema_calls.append(1))
    db.add_state_listener(lambda: state_calls.append(1))
    db.execute("CREATE TABLE t (a)", source=SOURCE_USER)
    db.fetchall("SELECT * FROM t")
    assert [e.sql for e in entries] == ["BEGIN", "CREATE TABLE t (a)", "SELECT * FROM t"]
    assert entries[1].source == "user" and entries[0].source == "app"
    assert schema_calls and state_calls
    with pytest.raises(sqlite3.Error):
        db.execute("SELECT * FROM nope")
    assert entries[-1].error


def test_savepoint_rolls_back_only_inner(people_db):
    people_db.execute("UPDATE people SET age = 99 WHERE id = 1")
    with pytest.raises(sqlite3.Error):
        with people_db.savepoint():
            people_db.execute("DELETE FROM people")
            people_db.execute("INSERT INTO nope VALUES (1)")
    assert people_db.in_transaction
    assert people_db.fetchone("SELECT COUNT(*) FROM people") == (4,)
    assert people_db.fetchone("SELECT age FROM people WHERE id = 1") == (99,)


def test_failed_savepoint_leaves_no_empty_transaction(people_db):
    with pytest.raises(sqlite3.Error):
        with people_db.savepoint():
            people_db.execute("DELETE FROM people")
            people_db.execute("INSERT INTO nope VALUES (1)")
    assert not people_db.in_transaction
    assert people_db.fetchone("SELECT COUNT(*) FROM people") == (4,)


def test_executemany_and_fetch_helpers(db):
    db.execute("CREATE TABLE t (a, b)")
    assert db.executemany("INSERT INTO t VALUES (?, ?)", [(1, "x"), (2, "y")]) == 2
    cols, rows = db.fetch_with_columns("SELECT a, b FROM t ORDER BY a")
    assert cols == ["a", "b"] and rows == [(1, "x"), (2, "y")]
    assert db.fetchone("SELECT b FROM t WHERE a = ?", (2,)) == ("y",)


def test_iter_rows_batches(db):
    db.execute("CREATE TABLE t (a)")
    db.executemany("INSERT INTO t VALUES (?)", [(i,) for i in range(25)])
    assert [r[0] for r in db.iter_rows("SELECT a FROM t ORDER BY a", batch_size=10)] == \
        list(range(25))


def test_iter_rows_runs_the_query_once_and_releases_the_table(db):
    db.execute("CREATE TABLE t (a)")
    db.executemany("INSERT INTO t VALUES (?)", [(i,) for i in range(50)])
    db.commit()
    entries = []
    db.add_log_listener(entries.append)
    rows = db.iter_rows("SELECT a FROM t", batch_size=10)
    assert next(rows) == (0,)
    rows.close()  # stopped half-way
    assert len(entries) == 1
    db.execute("DROP TABLE t")


def test_tools(people_db):
    assert people_db.integrity_check() == ["ok"]
    assert people_db.foreign_key_check() == []
    people_db.vacuum()
    people_db.execute("DELETE FROM people")
    with pytest.raises(sqlite3.OperationalError):
        people_db.vacuum()
    assert people_db.sqlite_version()
    people_db.interrupt()  # harmless when nothing runs


def test_failed_open_keeps_the_current_database(people_db, tmp_path):
    bad = tmp_path / "bad.db"
    bad.write_bytes(b"this is not a database at all, definitely not" * 10)
    path = people_db.path
    with pytest.raises(sqlite3.DatabaseError):
        people_db.open(bad)
    with pytest.raises(FileNotFoundError):
        people_db.open(tmp_path / "missing.db")
    assert people_db.path == path
    assert people_db.fetchone("SELECT COUNT(*) FROM people") == (4,)
