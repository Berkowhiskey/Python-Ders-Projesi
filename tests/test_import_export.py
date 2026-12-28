import pytest

from app.core import import_export as ie
from app.core import schema
from app.core.import_export import CsvOptions


def test_csv_roundtrip_turkish(people_db, tmp_path):
    for encoding in ("utf-8", "utf-8-sig", "cp1254"):
        path = tmp_path / f"people_{encoding}.csv"
        opts = CsvOptions(delimiter=";", encoding=encoding)
        assert ie.export_table_csv(people_db, "people", path, opts) == 4
        cols, rows = ie.read_csv_preview(path, opts)
        assert cols == ["id", "name", "age", "city"]
        assert rows[2] == ["3", "Çağla", "22", ""]
        table = f"imported_{encoding.replace('-', '_')}"
        assert ie.import_csv(people_db, path, table, CsvOptions(
            delimiter=";", encoding=encoding, empty_as_null=True)) == 4
        assert people_db.fetchall(f'SELECT * FROM "{table}" ORDER BY id') == \
            people_db.fetchall("SELECT * FROM people ORDER BY id")


def test_csv_import_types_and_quotes(db, tmp_path):
    path = tmp_path / "data.csv"
    path.write_text('ad,"puan",oran\n"Şule, Ö.",10,1.5\nİrem,7,\n', encoding="utf-8")
    assert ie.import_csv(db, path, "tablo adı", CsvOptions()) == 2
    cols = {c.name: c.type for c in schema.get_columns(db, "tablo adı")}
    assert cols == {"ad": "TEXT", "puan": "INTEGER", "oran": "REAL"}
    assert db.fetchone('SELECT ad, puan FROM "tablo adı" WHERE puan = 10') == ("Şule, Ö.", 10)
    db.rollback()
    assert "tablo adı" not in schema.list_tables(db)


def test_csv_import_no_header_into_existing(people_db, tmp_path):
    path = tmp_path / "more.csv"
    path.write_text("10\tZeynep\t28\tBursa\n11\tOğuz\t33\tKonya\n", encoding="utf-8")
    opts = CsvOptions(delimiter="\t", has_header=False)
    cols, rows = ie.read_csv_preview(path, opts)
    assert cols == ["field1", "field2", "field3", "field4"] and len(rows) == 2
    assert ie.import_csv(people_db, path, "people", opts, create_table=False) == 2
    assert people_db.fetchone("SELECT city FROM people WHERE id = 11") == ("Konya",)
    with pytest.raises(ValueError):
        ie.import_csv(people_db, path, "missing", opts, create_table=False)


def test_infer_column_types():
    assert ie.infer_column_types([["1", "1.5", "x", ""], ["-2", "3", "4", ""]], 4) == \
        ["INTEGER", "REAL", "TEXT", "TEXT"]


def test_infer_types_keeps_identifiers_as_text():
    rows = [["05321234567", "+905321234567", "0", "0.5", "-7", "99999999999999999999", "007.5"]]
    assert ie.infer_column_types(rows, 7) == \
        ["TEXT", "TEXT", "INTEGER", "REAL", "INTEGER", "TEXT", "TEXT"]


def test_csv_import_keeps_leading_zeros(db, tmp_path):
    path = tmp_path / "tel.csv"
    # the first leading zero appears long after the preview rows
    lines = [f"{i},{i}" for i in range(1, 1200)] + ["1200,05321234567"]
    path.write_text("id,telefon\n" + "\n".join(lines) + "\n", encoding="utf-8")
    assert ie.import_csv(db, path, "t", CsvOptions()) == 1200
    assert db.fetchone("SELECT telefon FROM t WHERE id = 1200") == ("05321234567",)
    assert {c.name: c.type for c in schema.get_columns(db, "t")} == \
        {"id": "INTEGER", "telefon": "TEXT"}


def test_write_csv_blob_and_null(tmp_path):
    path = tmp_path / "o.csv"
    ie.write_csv(path, ["a", "b"], [(None, b"\x01\x02")], CsvOptions())
    assert path.read_text(encoding="utf-8").splitlines() == ["a,b", ",0102"]


def test_sql_dump_roundtrip(sample_db, tmp_path, db):
    path = tmp_path / "dump.sql"
    inserts = ie.export_sql_dump(sample_db, path)
    assert inserts > 1000
    text = path.read_text(encoding="utf-8")
    assert "CREATE TRIGGER" in text and "CREATE VIEW" in text and "X'89504E47" in text
    executed = ie.import_sql_dump(db, path)
    assert executed > inserts
    for table in schema.list_tables(sample_db):
        assert db.fetchall(f'SELECT * FROM "{table}"') == \
            sample_db.fetchall(f'SELECT * FROM "{table}"')
    assert schema.list_views(db) == ["musteri_siparis_ozeti"]
    assert schema.list_triggers(db) == ["trg_siparis_detay_stok"]
    assert db.in_transaction  # revertible
    db.rollback()
    assert schema.list_tables(db) == []


def test_sql_dump_with_full_text_search_tables(db, tmp_path):
    db.execute("CREATE TABLE notlar (id INTEGER PRIMARY KEY, metin TEXT)")
    db.execute("CREATE TABLE ara_config (a)")  # user table that only looks similar
    db.execute("INSERT INTO notlar VALUES (7, 'merhaba dünya')")
    db.execute("CREATE VIRTUAL TABLE belge USING fts5(baslik, govde)")
    db.execute("INSERT INTO belge (rowid, baslik, govde) VALUES (42, 'ilk', 'sqlite arama')")
    db.execute("CREATE VIRTUAL TABLE eski USING fts4(x)")
    db.execute("INSERT INTO eski VALUES ('dört')")
    db.execute("CREATE VIRTUAL TABLE dis USING fts5(metin, content='notlar', content_rowid='id')")
    db.execute("INSERT INTO dis (rowid, metin) SELECT id, metin FROM notlar")
    db.execute("CREATE VIRTUAL TABLE bos USING fts5(x, content='')")
    db.execute("INSERT INTO bos (rowid, x) VALUES (1, 'kelime')")
    db.execute("CREATE VIRTUAL TABLE alan USING rtree(id, x1, x2)")
    db.execute("INSERT INTO alan VALUES (1, 0.5, 2.5)")
    assert "belge_data" in schema.shadow_tables(db)
    assert "ara_config" not in schema.shadow_tables(db)
    before = set(schema.list_tables(db))
    ie.export_sql_dump(db, tmp_path / "fts.sql")
    db.rollback()
    ie.import_sql_dump(db, tmp_path / "fts.sql")
    assert set(schema.list_tables(db)) == before
    assert db.fetchall("SELECT rowid FROM belge WHERE belge MATCH 'arama'") == [(42,)]
    assert db.fetchall("SELECT x FROM eski WHERE eski MATCH 'dört'") == [("dört",)]
    assert db.fetchall("SELECT rowid FROM dis WHERE dis MATCH 'merhaba'") == [(7,)]
    assert db.fetchall("SELECT * FROM alan") == [(1, 0.5, 2.5)]


def test_sql_dump_schema_only_selected(sample_db, tmp_path, db):
    path = tmp_path / "schema.sql"
    assert ie.export_sql_dump(sample_db, path, tables=["kategoriler", "urunler"],
                              include_data=False) == 0
    ie.import_sql_dump(db, path)
    assert schema.list_tables(db) == ["kategoriler", "urunler"]
    assert db.fetchone("SELECT COUNT(*) FROM urunler") == (0,)


def test_sql_dump_data_only(people_db, tmp_path):
    path = tmp_path / "data.sql"
    ie.export_sql_dump(people_db, path, include_schema=False)
    assert "CREATE TABLE" not in path.read_text(encoding="utf-8")


def test_sql_dump_import_error_rolls_back(db, tmp_path):
    path = tmp_path / "bad.sql"
    path.write_text("CREATE TABLE a (x);\nINSERT INTO a VALUES (1);\nINSERT INTO nope VALUES (2);",
                    encoding="utf-8")
    with pytest.raises(ie.DumpImportError) as info:
        ie.import_sql_dump(db, path)
    assert info.value.line == 3 and info.value.index == 2
    assert schema.list_tables(db) == []
