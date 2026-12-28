import pytest

from app.core import formats, schema
from app.core import import_export as ie
from app.core.import_export import CsvOptions
from app.core.progress import OperationCancelled, replace_when_done, track


def _cancel_at(share):
    def progress(done, total):
        if done >= total * share:
            raise OperationCancelled
    return progress


@pytest.fixture
def big_db(db):
    db.execute("CREATE TABLE t (a INTEGER, b TEXT)")
    db.executemany("INSERT INTO t VALUES (?, ?)", [(i, f"değer {i}") for i in range(5000)])
    db.commit()
    return db


def test_track_reports_and_passes_items_through():
    calls = []
    assert list(track(range(1200), 1200, lambda d, t: calls.append((d, t)))) == list(range(1200))
    assert calls == [(500, 1200), (1000, 1200)]


def test_replace_when_done(tmp_path):
    target = tmp_path / "a.txt"
    target.write_text("old")
    with pytest.raises(RuntimeError), replace_when_done(target) as partial:
        partial.write_text("half")
        raise RuntimeError
    assert target.read_text() == "old" and list(tmp_path.iterdir()) == [target]
    with replace_when_done(target) as partial:
        partial.write_text("new")
    assert target.read_text() == "new" and list(tmp_path.iterdir()) == [target]


def test_progress_grows_to_the_total(big_db, tmp_path):
    for operation in (
        lambda p: ie.export_table_csv(big_db, "t", tmp_path / "t.csv", CsvOptions(), progress=p),
        lambda p: ie.import_csv(big_db, tmp_path / "t.csv", "t_csv", CsvOptions(), progress=p),
        lambda p: ie.export_sql_dump(big_db, tmp_path / "t.sql", tables=["t"], progress=p),
        lambda p: formats.export_table(big_db, "t", tmp_path / "t.json", "json", p),
        lambda p: formats.import_json(big_db, tmp_path / "t.json", "t_json", p),
    ):
        calls = []
        assert operation(lambda done, total, c=calls: c.append(done / total)) == 5000
        assert calls == sorted(calls) and calls[-1] > 0.75 and calls[-1] <= 1


@pytest.mark.parametrize("share", [0.1, 0.7])  # while guessing types / while inserting
def test_cancelled_import_is_undone(big_db, tmp_path, share):
    path = tmp_path / "t.csv"
    ie.export_table_csv(big_db, "t", path, CsvOptions())
    with pytest.raises(OperationCancelled):
        ie.import_csv(big_db, path, "yeni", CsvOptions(), progress=_cancel_at(share))
    assert schema.list_tables(big_db) == ["t"] and not big_db.in_transaction
    big_db.execute("DELETE FROM t WHERE a = 0")  # a pending change survives a cancel
    with pytest.raises(OperationCancelled):
        ie.import_csv(big_db, path, "t", CsvOptions(), create_table=False,
                      progress=_cancel_at(share))
    assert big_db.in_transaction and schema.row_count(big_db, "t") == 4999


def test_cancelled_json_and_sql_import_is_undone(big_db, tmp_path):
    formats.export_table(big_db, "t", tmp_path / "t.json", "json")
    ie.export_sql_dump(big_db, tmp_path / "t.sql")
    big_db.execute("ALTER TABLE t RENAME TO old")
    big_db.commit()
    with pytest.raises(OperationCancelled):
        formats.import_json(big_db, tmp_path / "t.json", "j", _cancel_at(0.5))
    with pytest.raises(OperationCancelled):
        ie.import_sql_dump(big_db, tmp_path / "t.sql", progress=_cancel_at(0.5))
    assert schema.list_tables(big_db) == ["old"] and not big_db.in_transaction


def test_cancelled_export_keeps_the_old_file(big_db, tmp_path):
    cancel = _cancel_at(0.5)
    for name, export in (
        ("a.csv", lambda p: ie.export_table_csv(big_db, "t", p, CsvOptions(), progress=cancel)),
        ("a.sql", lambda p: ie.export_sql_dump(big_db, p, progress=cancel)),
        ("a.html", lambda p: formats.export_table(big_db, "t", p, "html", cancel)),
    ):
        path = tmp_path / name
        path.write_text("önceki", encoding="utf-8")
        with pytest.raises(OperationCancelled):
            export(path)
        assert path.read_text(encoding="utf-8") == "önceki"
    assert not list(tmp_path.glob("*.part"))
    big_db.execute("DROP TABLE t")  # no unfinished read keeps the table locked
