"""Tests for database statistics."""

from __future__ import annotations

from app.core.stats import database_stats, object_sizes


def test_database_stats_sample(sample_db):
    stats = database_stats(sample_db)
    assert stats.table_count == 7 and stats.view_count == 1
    assert stats.index_count >= 1 and stats.trigger_count == 1
    by_name = {t.name: t for t in stats.tables}
    assert by_name["musteriler"].rows == 200 and by_name["siparisler"].rows == 500
    assert by_name["siparisler"].indexes >= 1
    assert by_name["çalışanlar"].columns > 3
    assert stats.total_rows == sum(t.rows for t in stats.tables)
    assert stats.page_size > 0 and stats.page_count > 0
    assert stats.file_size == stats.page_size * stats.page_count
    assert 0 < stats.used_bytes <= stats.file_size
    assert stats.encoding.upper().startswith("UTF") and stats.sqlite_version
    assert not sample_db.in_transaction


def test_database_stats_empty_and_sizes(db):
    stats = database_stats(db)
    assert stats.tables == [] and stats.total_rows == 0 and stats.table_count == 0
    sizes = object_sizes(db)
    assert sizes is None or isinstance(sizes, dict)  # depends on how SQLite was compiled
    db.execute('CREATE TABLE "a b" (x)')
    db.execute('INSERT INTO "a b" VALUES (1)')
    assert database_stats(db).tables[0].rows == 1  # pending (uncommitted) rows count too
