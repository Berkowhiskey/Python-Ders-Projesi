import pytest

from app.core import schema
from app.core import table_ops as ops
from app.core.table_ops import ColumnDef, IndexDef, TableDef


def test_build_create_table_sql_basic():
    t = TableDef("çalışan bilgileri", [
        ColumnDef("id", "INTEGER", primary_key=True, autoincrement=True),
        ColumnDef("ad", "TEXT", not_null=True, unique=True),
        ColumnDef("maas", "REAL", default="0", check="maas >= 0"),
        ColumnDef("sehir", "TEXT", default="İzmir"),
        ColumnDef("bolum_id", "INTEGER", fk_table="bölümler", fk_column="id",
                  fk_actions="ON DELETE CASCADE"),
    ])
    sql = ops.build_create_table_sql(t)
    assert sql.startswith('CREATE TABLE "çalışan bilgileri" (')
    assert '"id" INTEGER PRIMARY KEY AUTOINCREMENT' in sql
    assert '"ad" TEXT NOT NULL UNIQUE' in sql
    assert '"maas" REAL DEFAULT 0 CHECK (maas >= 0)' in sql
    assert "DEFAULT 'İzmir'" in sql
    assert 'REFERENCES "bölümler"("id") ON DELETE CASCADE' in sql


def test_build_create_table_composite_pk_and_without_rowid(db):
    t = TableDef("x", [ColumnDef("a", "INTEGER", primary_key=True),
                       ColumnDef("b", "TEXT", primary_key=True)], without_rowid=True)
    sql = ops.build_create_table_sql(t)
    assert 'PRIMARY KEY ("a", "b")' in sql and sql.endswith("WITHOUT ROWID")
    ops.create_table(db, t)
    assert schema.get_primary_key(db, "x") == ["a", "b"]


def test_format_default():
    assert ops.format_default("12") == "12"
    assert ops.format_default("-1.5") == "-1.5"
    assert ops.format_default("CURRENT_TIMESTAMP") == "CURRENT_TIMESTAMP"
    assert ops.format_default("(datetime('now'))") == "(datetime('now'))"
    assert ops.format_default("'x'") == "'x'"
    assert ops.format_default("it's") == "'it''s'"


def test_validate_table_def():
    assert ops.validate_table_def(TableDef("t", [ColumnDef("a")])) == []
    codes = {c for c, _ in ops.validate_table_def(TableDef("", []))}
    assert codes == {"empty_table_name", "no_columns"}
    codes = {c for c, _ in ops.validate_table_def(
        TableDef("t", [ColumnDef("a", "TEXT", primary_key=True, autoincrement=True),
                       ColumnDef("A"), ColumnDef("b", "bad;type")]))}
    assert codes == {"autoincrement_requires_integer_pk", "duplicate_column", "invalid_type"}
    codes = {c for c, _ in ops.validate_table_def(TableDef("t", [ColumnDef("a")],
                                                           without_rowid=True))}
    assert "without_rowid_requires_pk" in codes


def test_create_index_and_drop(people_db):
    idx = IndexDef("idx ad", "people", [("name", "ASC"), ("age", "DESC")], unique=False)
    assert ops.build_create_index_sql(idx) == \
        'CREATE INDEX "idx ad" ON "people" ("name", "age" DESC)'
    ops.create_index(people_db, idx)
    assert "idx ad" in schema.list_indexes(people_db)
    uidx = IndexDef("u", "people", [("name", "ASC")], unique=True, where="age > 18")
    assert ops.build_create_index_sql(uidx).startswith("CREATE UNIQUE INDEX")
    with pytest.raises(ValueError):
        ops.create_index(people_db, IndexDef("e", "people", []))
    ops.drop_object(people_db, "index", "idx ad")
    assert schema.list_indexes(people_db) == []
    with pytest.raises(ValueError):
        ops.build_drop_sql("database", "x")


def test_drop_all_types(sample_db):
    ops.drop_object(sample_db, "trigger", "trg_siparis_detay_stok")
    ops.drop_object(sample_db, "view", "musteri_siparis_ozeti")
    ops.drop_object(sample_db, "table", "stok_hareketleri")
    assert "stok_hareketleri" not in schema.list_tables(sample_db)
    sample_db.rollback()
    assert "stok_hareketleri" in schema.list_tables(sample_db)


def test_simple_alter_helpers(people_db):
    ops.rename_table(people_db, "people", "kişiler")
    ops.add_column(people_db, "kişiler", ColumnDef("email", "TEXT"))
    ops.rename_column(people_db, "kişiler", "email", "e-posta")
    ops.drop_column(people_db, "kişiler", "e-posta")
    assert schema.get_column_names(people_db, "kişiler") == ["id", "name", "age", "city"]


def test_parse_create_table_roundtrip():
    sql = (
        'CREATE TABLE IF NOT EXISTS "my ""t""" (\n'
        "  id INTEGER PRIMARY KEY AUTOINCREMENT, -- comment\n"
        "  [ad soyad] VARCHAR(50) NOT NULL UNIQUE COLLATE NOCASE,\n"
        "  fiyat DECIMAL(10, 2) DEFAULT 0 CHECK (fiyat >= 0 AND fiyat < 1e9),\n"
        "  kat_id INTEGER REFERENCES kategoriler(id) ON DELETE SET NULL,\n"
        "  zaman TEXT DEFAULT (datetime('now')),\n"
        "  CONSTRAINT u1 UNIQUE (fiyat, kat_id)\n)"
    )
    t = ops.parse_create_table(sql)
    assert t.name == 'my "t"'
    names = [c.name for c in t.columns]
    assert names == ["id", "ad soyad", "fiyat", "kat_id", "zaman"]
    c = {c.name: c for c in t.columns}
    assert c["id"].primary_key and c["id"].autoincrement
    assert c["ad soyad"].type == "VARCHAR(50)" and c["ad soyad"].not_null and c["ad soyad"].unique
    assert c["ad soyad"].collate == "NOCASE"
    assert c["fiyat"].type == "DECIMAL(10, 2)" and c["fiyat"].default == "0"
    assert c["fiyat"].check == "fiyat >= 0 AND fiyat < 1e9"
    assert c["kat_id"].fk_table == "kategoriler" and c["kat_id"].fk_column == "id"
    assert c["kat_id"].fk_actions == "ON DELETE SET NULL"
    assert c["zaman"].default == "(datetime('now'))"
    assert t.constraints == ["CONSTRAINT u1 UNIQUE(fiyat, kat_id)"]
    assert all(col.original_name == col.name for col in t.columns)


def test_parse_table_level_pk():
    t = ops.parse_create_table('CREATE TABLE x ("a" INTEGER, b TEXT, PRIMARY KEY("a" '
                               "AUTOINCREMENT)) ")
    assert t.columns[0].primary_key and t.columns[0].autoincrement
    t = ops.parse_create_table("CREATE TABLE y (a, b, PRIMARY KEY (a, b)) WITHOUT ROWID")
    assert all(c.primary_key for c in t.columns) and t.without_rowid


def test_load_table_def_sample(sample_db):
    for table in schema.list_tables(sample_db):
        t = ops.load_table_def(sample_db, table)
        assert [c.name for c in t.columns] == schema.get_column_names(sample_db, table)
    t = ops.load_table_def(sample_db, "urunler")
    assert t.columns[0].autoincrement
    assert {c.name: c for c in t.columns}["fiyat"].check == "fiyat >= 0"


def test_plan_simple_alter():
    old = TableDef("t", [ColumnDef("a", "INTEGER", original_name="a"),
                         ColumnDef("b", "TEXT", original_name="b")])
    new = TableDef("t2", [ColumnDef("a", "INTEGER", original_name="a"),
                          ColumnDef("c", "TEXT", original_name="b"),
                          ColumnDef("d", "REAL")])
    stmts = ops.plan_simple_alter(old, new)
    assert stmts == [
        'ALTER TABLE "t" RENAME TO "t2"',
        'ALTER TABLE "t2" RENAME COLUMN "b" TO "c"',
        'ALTER TABLE "t2" ADD COLUMN "d" REAL',
    ]
    changed_type = TableDef("t", [ColumnDef("a", "TEXT", original_name="a"),
                                  ColumnDef("b", "TEXT", original_name="b")])
    assert ops.plan_simple_alter(old, changed_type) is None
    reordered = TableDef("t", [ColumnDef("b", "TEXT", original_name="b"),
                               ColumnDef("a", "INTEGER", original_name="a")])
    assert ops.plan_simple_alter(old, reordered) is None


def test_alter_table_rebuild_keeps_data_indexes_and_revert(sample_db):
    old = ops.load_table_def(sample_db, "siparisler")
    new = ops.load_table_def(sample_db, "siparisler")
    for col in new.columns:
        if col.name == "durum":
            col.type = "VARCHAR(20)"  # type change -> rebuild
        if col.name == "toplam":
            col.name = "tutar"  # rename at the same time
    new.columns.insert(1, ColumnDef("not", "TEXT"))  # insert in the middle -> rebuild
    new.name = "sipariş"
    before = sample_db.fetchone("SELECT COUNT(*), SUM(toplam) FROM siparisler")
    warnings = ops.alter_table(sample_db, old, new)
    assert warnings == []
    cols = schema.get_column_names(sample_db, "sipariş")
    assert cols[:2] == ["id", "not"] and "tutar" in cols
    assert sample_db.fetchone('SELECT COUNT(*), SUM(tutar) FROM "sipariş"') == before
    assert "idx_siparisler_musteri" in schema.list_indexes(sample_db)
    assert sample_db.integrity_check() == ["ok"]
    # view still works through the rename
    assert sample_db.fetchone("SELECT COUNT(*) FROM musteri_siparis_ozeti")[0] == 200
    sample_db.rollback()
    assert "siparisler" in schema.list_tables(sample_db)
    assert "sipariş" not in schema.list_tables(sample_db)


def test_alter_table_simple_path(people_db):
    old = ops.load_table_def(people_db, "people")
    new = ops.load_table_def(people_db, "people")
    new.columns = [c for c in new.columns if c.name != "city"]
    new.columns.append(ColumnDef("email", "TEXT"))
    assert ops.alter_table(people_db, old, new) == []
    assert schema.get_column_names(people_db, "people") == ["id", "name", "age", "email"]


def test_alter_table_with_foreign_keys_on_raises(people_db):
    people_db.execute("PRAGMA foreign_keys = ON")
    old = ops.load_table_def(people_db, "people")
    new = ops.load_table_def(people_db, "people")
    new.columns[2].type = "TEXT"
    with pytest.raises(ops.ForeignKeysEnabledError):
        ops.alter_table(people_db, old, new)
    assert ops.foreign_keys_enabled(people_db)


def test_alter_table_invalid_definition(people_db):
    old = ops.load_table_def(people_db, "people")
    new = ops.load_table_def(people_db, "people")
    new.columns[1].name = ""
    with pytest.raises(ValueError):
        ops.alter_table(people_db, old, new)
