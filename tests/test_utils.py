from app.core import utils
from app.core.utils import quote_identifier, split_sql_statements, sql_literal


def test_quote_identifier_weird_names():
    assert quote_identifier("my table") == '"my table"'
    assert quote_identifier("çalışan_bilgileri") == '"çalışan_bilgileri"'
    assert quote_identifier('a"b') == '"a""b"'


def test_quote_identifier_roundtrip_in_sqlite(db):
    for name in ["my table", "çalışan_bilgileri", 'a"b', "select"]:
        db.execute(f"CREATE TABLE {quote_identifier(name)} ({quote_identifier(name)} TEXT)")
        db.execute(f"INSERT INTO {quote_identifier(name)} VALUES (?)", ("x",))
        assert db.fetchone(f"SELECT * FROM {quote_identifier(name)}") == ("x",)


def test_sql_literal():
    assert sql_literal(None) == "NULL"
    assert sql_literal(5) == "5"
    assert sql_literal(1.5) == "1.5"
    assert sql_literal("it's") == "'it''s'"
    assert sql_literal(b"\x01\xff") == "X'01FF'"
    assert sql_literal(True) == "1"


def sqls(text):
    return [s.sql for s in split_sql_statements(text)]


def test_split_simple():
    assert sqls("SELECT 1; SELECT 2;") == ["SELECT 1;", "SELECT 2;"]
    assert sqls("SELECT 1") == ["SELECT 1"]
    assert sqls("") == []
    assert sqls("  ;  ; ") == []


def test_split_semicolon_in_string_and_identifier():
    text = "INSERT INTO t VALUES ('a;b'); SELECT \"x;y\" FROM t; SELECT [p;q], `r;s`"
    assert sqls(text) == ["INSERT INTO t VALUES ('a;b');", 'SELECT "x;y" FROM t;',
                          "SELECT [p;q], `r;s`"]


def test_split_escaped_quotes():
    assert sqls("SELECT 'it''s; ok'; SELECT 2") == ["SELECT 'it''s; ok';", "SELECT 2"]


def test_split_comments():
    text = "-- comment; here\nSELECT 1; /* block ; comment */ SELECT 2; -- trailing;"
    result = split_sql_statements(text)
    assert [s.sql for s in result] == ["SELECT 1;", "SELECT 2;"]
    assert result[0].line == 2


def test_split_trigger_body():
    text = (
        "CREATE TRIGGER trg AFTER INSERT ON t BEGIN\n"
        "  UPDATE t SET a = 1; INSERT INTO log VALUES (1);\nEND;\nSELECT 1;"
    )
    result = sqls(text)
    assert len(result) == 2
    assert result[0].startswith("CREATE TRIGGER") and result[0].endswith("END;")


def test_split_line_numbers():
    result = split_sql_statements("SELECT 1;\n\nSELECT 2;\nSELECT\n3;")
    assert [s.line for s in result] == [1, 3, 4]


def test_strip_comments_keeps_strings():
    assert utils.strip_comments("SELECT '--x' -- c\n").strip() == "SELECT '--x'"


def test_statement_classification():
    assert utils.statement_keyword("  -- x\n select 1") == "SELECT"
    assert utils.is_write_statement("insert into t values (1)")
    assert utils.is_write_statement("WITH x AS (SELECT 1) DELETE FROM t")
    assert not utils.is_write_statement("WITH x AS (SELECT 'delete') SELECT * FROM x")
    assert not utils.is_write_statement("SELECT 1")
    assert utils.is_ddl_statement("DROP TABLE t")
    assert not utils.is_ddl_statement("SELECT 'create'")
    assert utils.is_transaction_statement("commit")
    assert utils.needs_no_transaction("VACUUM")
    assert utils.needs_no_transaction("PRAGMA foreign_keys = ON")
    assert utils.needs_no_transaction("pragma main.journal_mode=WAL")
    assert not utils.needs_no_transaction("PRAGMA foreign_keys")
    assert not utils.needs_no_transaction("PRAGMA user_version = 3")


def test_human_size():
    assert utils.human_size(10) == "10 B"
    assert utils.human_size(2048) == "2.0 KB"
    assert utils.human_size(5 * 1024 * 1024) == "5.0 MB"


def test_app_data_dir(monkeypatch, tmp_path):
    monkeypatch.delenv("PYDB_DATA_DIR", raising=False)
    assert utils.app_data_dir().name == ".pydbbrowser"
    monkeypatch.setenv("PYDB_DATA_DIR", str(tmp_path))
    assert utils.app_data_dir() == tmp_path


def test_split_line_numbers_and_speed_of_large_scripts():
    import time

    script = "-- header\n\n" + "INSERT INTO t\nVALUES ('a;b');\n" * 50_000
    start = time.perf_counter()
    statements = split_sql_statements(script)
    assert time.perf_counter() - start < 10  # used to grow with the square of the length
    assert len(statements) == 50_000
    assert [s.line for s in statements[:3]] == [3, 5, 7] and statements[-1].line == 100_001
