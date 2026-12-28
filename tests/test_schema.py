from app.core import schema


def test_list_objects_sample(sample_db):
    assert set(schema.list_tables(sample_db)) >= {
        "kategoriler", "urunler", "musteriler", "çalışanlar", "siparisler", "siparis_detaylari"
    }
    assert schema.list_views(sample_db) == ["musteri_siparis_ozeti"]
    assert schema.list_indexes(sample_db) == ["idx_siparisler_musteri"]
    assert schema.list_triggers(sample_db) == ["trg_siparis_detay_stok"]
    internal = schema.list_objects(sample_db, include_internal=True)
    assert any(o.name.startswith("sqlite_") for o in internal)


def test_columns_and_keys(sample_db):
    cols = schema.get_columns(sample_db, "urunler")
    assert [c.name for c in cols][:3] == ["id", "ad", "kategori_id"]
    assert cols[0].pk == 1 and cols[1].notnull
    assert schema.get_column_names(sample_db, "çalışanlar")[0] == "id"
    assert schema.get_primary_key(sample_db, "siparis_detaylari") == ["siparis_id", "urun_id"]
    fks = schema.get_foreign_keys(sample_db, "siparis_detaylari")
    assert {f.table for f in fks} == {"siparisler", "urunler"}
    assert any(f.on_delete == "CASCADE" for f in fks)


def test_indexes_and_create_sql(sample_db):
    idx = {i.name: i for i in schema.get_indexes(sample_db, "siparisler")}
    assert idx["idx_siparisler_musteri"].columns == ["musteri_id", "tarih"]
    assert schema.get_create_sql(sample_db, "urunler").startswith("CREATE TABLE")
    assert schema.get_create_sql(sample_db, "missing") is None
    assert schema.object_type(sample_db, "musteri_siparis_ozeti") == "view"
    assert schema.object_type(sample_db, "nope") is None


def test_rowid_flags_and_counts(db):
    db.execute("CREATE TABLE a (id INTEGER PRIMARY KEY AUTOINCREMENT, x)")
    db.execute("CREATE TABLE b (k TEXT PRIMARY KEY, v) WITHOUT ROWID")
    assert not schema.is_without_rowid(db, "a") and schema.is_without_rowid(db, "b")
    assert schema.has_autoincrement(db, "a") and not schema.has_autoincrement(db, "b")
    db.execute("INSERT INTO a (x) VALUES (1), (2)")
    assert schema.row_count(db, "a") == 2


def test_schema_map_weird_names(db):
    db.execute('CREATE TABLE "my table" ("a""b" TEXT, "çğü" INTEGER)')
    mapping = schema.get_schema_map(db)
    assert [c.name for c in mapping["my table"]] == ['a"b', "çğü"]


def test_generated_columns_everywhere(db, tmp_path):
    from app.core import browse, fake_data, formats, table_ops
    from app.core import import_export as ie
    from app.core.import_export import CsvOptions

    db.execute("CREATE TABLE g (id INTEGER PRIMARY KEY, a INT NOT NULL, "
               "b INT NOT NULL GENERATED ALWAYS AS (a * 2) STORED, c TEXT, "
               "d AS (a + 1))")
    db.execute("INSERT INTO g (a, c) VALUES (1, 'x')")
    assert schema.get_column_names(db, "g") == ["id", "a", "b", "c", "d"]
    assert schema.get_writable_columns(db, "g") == ["id", "a", "c"]
    assert [c.name for c in schema.get_columns(db, "g") if c.generated] == ["b", "d"]
    # dump round trip
    ie.export_sql_dump(db, tmp_path / "g.sql")
    db.execute("DROP TABLE g")
    ie.import_sql_dump(db, tmp_path / "g.sql")
    assert db.fetchall("SELECT * FROM g") == [(1, 1, 2, "x", 2)]
    # every way of adding rows skips them
    browse.insert_row(db, "g")
    assert fake_data.insert_fake_rows(db, "g", 3) == 3
    (tmp_path / "g.csv").write_text("id,a,c\n50,5,y\n", encoding="utf-8")
    ie.import_csv(db, tmp_path / "g.csv", "g", CsvOptions(), create_table=False)
    (tmp_path / "g.json").write_text('[{"id": 60, "a": 6, "b": 99}]', encoding="utf-8")
    formats.import_json(db, tmp_path / "g.json", "g")
    assert db.fetchone("SELECT b, d FROM g WHERE id = 50") == (10, 6)
    assert db.fetchone("SELECT b FROM g WHERE id = 60") == (12,)
    # Modify Table keeps the expression, also when the table is rebuilt
    old = table_ops.load_table_def(db, "g")
    new = table_ops.load_table_def(db, "g")
    new.columns[3].type = "VARCHAR(20)"
    assert table_ops.alter_table(db, old, new) == []
    assert [c.name for c in schema.get_columns(db, "g") if c.generated] == ["b", "d"]
    assert db.fetchone("SELECT a, b, c, d FROM g WHERE id = 50") == (5, 10, "y", 6)
