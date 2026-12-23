from app.core import query
from app.core.utils import split_sql_statements


def test_execute_script_results(people_db):
    script = query.execute_script(
        people_db,
        "UPDATE people SET age = age + 1; -- bump\nSELECT name FROM people WHERE name = 'a;b';"
        "\nSELECT name, age FROM people ORDER BY id;",
    )
    assert script.error is None
    assert len(script.results) == 3
    assert script.results[0].rows_affected == 4
    assert script.had_write and not script.had_ddl
    last = script.last_with_rows
    assert last.columns == ["name", "age"] and last.rows[0] == ("Ayşe", 31)
    assert last.statement.line == 3
    assert people_db.in_transaction


def test_execute_script_stops_at_error(people_db):
    script = query.execute_script(people_db, "SELECT 1;\nSELECT * FROM nope;\nSELECT 3;")
    err = script.error
    assert err is not None and "nope" in err.error
    assert err.statement.line == 2
    assert len(script.results) == 2


def test_execute_script_ddl_flag_and_line_offset(db):
    seen = []
    script = query.execute_script(db, "CREATE TABLE t (a);", line_offset=9, on_result=seen.append)
    assert script.had_ddl and seen[0].statement.line == 10


def test_execute_statement_truncates(db):
    db.execute("CREATE TABLE t (a)")
    db.executemany("INSERT INTO t VALUES (?)", [(i,) for i in range(20)])
    stmt = split_sql_statements("SELECT * FROM t")[0]
    result = query.execute_statement(db, stmt, max_rows=5)
    assert len(result.rows) == 5 and result.truncated
    assert result.returns_rows and result.elapsed_ms >= 0


def test_empty_result_set_still_has_columns(people_db):
    script = query.execute_script(people_db, "SELECT * FROM people WHERE 0")
    assert script.last_with_rows.columns[0] == "id"
    assert script.last_with_rows.rows == []
