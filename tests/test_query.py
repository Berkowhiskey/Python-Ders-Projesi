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


def test_query_plan(sample_db):
    from app.core.query import (
        PLAN_INDEX,
        PLAN_SCAN,
        PLAN_TEMP,
        build_plan_tree,
        explain_query_plan,
        plan_kind,
        statement_at,
    )

    roots = explain_query_plan(sample_db, "SELECT * FROM urunler WHERE ad LIKE 'a%'; SELECT 1")
    assert roots and roots[0].kind == PLAN_SCAN and "urunler" in roots[0].detail
    indexed = explain_query_plan(sample_db, "SELECT * FROM siparisler WHERE musteri_id = 3")
    assert indexed[0].kind == PLAN_INDEX and "idx_siparisler_musteri" in indexed[0].detail
    nested = explain_query_plan(
        sample_db, "SELECT kategori_id, COUNT(*) FROM urunler GROUP BY kategori_id "
                   "UNION SELECT id, 0 FROM kategoriler ORDER BY 1")
    flat = []

    def walk(nodes):
        for n in nodes:
            flat.append(n)
            walk(n.children)
    walk(nested)
    assert any(n.children for n in nested) and any(n.kind == PLAN_TEMP for n in flat)
    assert not sample_db.in_transaction  # EXPLAIN never starts a write transaction
    assert explain_query_plan(sample_db, "  ") == []
    assert plan_kind("SCAN CONSTANT ROW") == "other"
    tree = build_plan_tree([(2, 0, "a"), (3, 2, "b"), (5, 0, "c")])
    assert [n.detail for n in tree] == ["a", "c"] and tree[0].children[0].detail == "b"
    sql = "SELECT 1;\nSELECT 2;\n"
    assert statement_at(sql, 0).sql == "SELECT 1;"
    assert statement_at(sql, 12).sql == "SELECT 2;"
    assert statement_at(sql, len(sql)).sql == "SELECT 2;"
    assert statement_at("", 0) is None
