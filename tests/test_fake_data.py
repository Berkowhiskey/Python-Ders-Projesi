"""Tests for the test data generator."""

from __future__ import annotations

import random
import re

import pytest

from app.core import fake_data
from app.core.fake_data import (
    K_CITY,
    K_DATE,
    K_EMAIL,
    K_INT,
    K_MONEY,
    K_TEXT,
    guess_kind,
    insert_fake_rows,
    plan_table,
    preview,
)


@pytest.mark.parametrize(("name", "type_", "kind"), [
    ("eposta", "TEXT", K_EMAIL), ("sehir", "TEXT", K_CITY), ("fiyat", "REAL", K_MONEY),
    ("kayit_tarihi", "TEXT", K_DATE), ("sehir_kodu", "INTEGER", K_INT),
    ("baslik", "VARCHAR(20)", K_TEXT), ("x", "BLOB", fake_data.K_BLOB),
    ("dogum", "DATE", K_DATE), ("created_at", "", fake_data.K_DATETIME),
])
def test_guess_kind(name, type_, kind):
    assert guess_kind(name, type_) == kind


def test_plan_sample_tables(sample_db):
    plan = plan_table(sample_db, "musteriler")
    names = [c.name for c in plan.columns]
    assert "id" not in names  # INTEGER PRIMARY KEY is left to SQLite
    kinds = {c.name: c.kind for c in plan.columns}
    assert kinds["eposta"] == K_EMAIL and kinds["sehir"] == K_CITY
    siparis = plan_table(sample_db, "siparisler")
    musteri = next(c for c in siparis.columns if c.name == "musteri_id")
    assert musteri.choices and len(musteri.choices) == 200  # existing parent ids


def test_insert_respects_foreign_keys_and_is_revertable(sample_db):
    sample_db.execute("PRAGMA foreign_keys = ON")
    before = sample_db.fetchone("SELECT COUNT(*) FROM siparisler")[0]
    assert insert_fake_rows(sample_db, "siparisler", 150, seed=1) == 150
    assert sample_db.fetchone("SELECT COUNT(*) FROM siparisler")[0] == before + 150
    assert sample_db.foreign_key_check() == []
    orphans = sample_db.fetchone(
        "SELECT COUNT(*) FROM siparisler WHERE musteri_id NOT IN (SELECT id FROM musteriler)")
    assert orphans == (0,)
    emails = [r[0] for r in sample_db.fetchall("SELECT eposta FROM musteriler")]
    assert insert_fake_rows(sample_db, "musteriler", 20, seed=2) == 20
    new = [r[0] for r in sample_db.fetchall("SELECT eposta FROM musteriler")][len(emails):]
    assert all(e is None or re.fullmatch(r"[a-z.]+\d+@[a-z.]+", e) for e in new)
    row = sample_db.fetchone("SELECT ad, soyad, eposta FROM musteriler ORDER BY id DESC LIMIT 1")
    if row[2] is not None:  # the address is built from the same row's name
        assert row[2].startswith(fake_data.to_ascii(f"{row[0]}.{row[1]}").lower())
    assert sample_db.in_transaction
    sample_db.rollback()
    assert sample_db.fetchone("SELECT COUNT(*) FROM siparisler")[0] == before


def test_composite_pk_unique_and_check(db):
    db.execute("CREATE TABLE p (id INTEGER PRIMARY KEY, ad TEXT)")
    db.executemany("INSERT INTO p (ad) VALUES (?)", [("a",), ("b",), ("c",)])
    db.execute('CREATE TABLE "my çizelge" (p1 INTEGER NOT NULL REFERENCES p(id), '
               "p2 INTEGER NOT NULL REFERENCES p(id), kod TEXT UNIQUE NOT NULL, "
               "puan INTEGER CHECK (puan > 900), PRIMARY KEY (p1, p2))")
    inserted = insert_fake_rows(db, "my çizelge", 9, seed=3)
    assert 1 <= inserted <= 9  # only 9 (p1, p2) pairs exist; CHECK rejects some
    rows = db.fetchall('SELECT p1, p2, kod, puan FROM "my çizelge"')
    assert len({(r[0], r[1]) for r in rows}) == len(rows)
    assert len({r[2] for r in rows}) == len(rows)
    assert all(r[3] is None or r[3] > 900 for r in rows)


def test_missing_parent_and_preview(db):
    db.execute("CREATE TABLE parent (id INTEGER PRIMARY KEY)")
    db.execute("CREATE TABLE child (pid INTEGER NOT NULL REFERENCES parent(id), ad TEXT)")
    with pytest.raises(ValueError, match="parent"):
        insert_fake_rows(db, "child", 5)
    columns, rows = preview(db, "child", 3, seed=4)
    assert columns == ["pid", "ad"] and len(rows) == 3 and rows[0][0] is None
    db.execute("CREATE TABLE only_id (id INTEGER PRIMARY KEY)")
    assert insert_fake_rows(db, "only_id", 4) == 4


def test_generation_is_deterministic_with_seed(sample_db):
    plan = plan_table(sample_db, "urunler")
    a = fake_data.generate_rows(plan, 5, random.Random(7))
    b = fake_data.generate_rows(plan, 5, random.Random(7))
    assert a == b
