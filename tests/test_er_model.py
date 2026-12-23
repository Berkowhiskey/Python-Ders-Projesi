"""Tests for the ER model and its automatic layout."""

from __future__ import annotations

from app.core.er_model import (
    ErModel,
    ErRelation,
    ErTable,
    auto_layout,
    build_er_model,
    compute_levels,
)


def test_build_er_model_sample(sample_db):
    model = build_er_model(sample_db)
    names = {t.name for t in model.tables}
    assert {"kategoriler", "urunler", "siparisler", "çalışanlar"} <= names
    assert all(not t.is_view for t in model.tables)
    urunler = model.table("URUNLER")  # case-insensitive lookup
    assert urunler is not None
    kat = next(c for c in urunler.columns if c.name == "kategori_id")
    assert kat.fk and not kat.pk
    assert next(c for c in urunler.columns if c.name == "id").pk
    rel = next(r for r in model.relations if r.table == "urunler")
    assert rel.ref_table == "kategoriler" and rel.columns == ("kategori_id",)
    assert any(r.is_self for r in model.relations)  # çalışanlar.yonetici_id


def test_build_er_model_views_and_implicit_pk(db):
    db.execute('CREATE TABLE "a b" (x INTEGER PRIMARY KEY, y TEXT)')
    db.execute('CREATE TABLE c (id INTEGER, ref INTEGER REFERENCES "a b", '
               "ghost INTEGER REFERENCES missing(id))")
    db.execute('CREATE VIEW v AS SELECT * FROM "a b"')
    model = build_er_model(db, include_views=True)
    assert model.table("v").is_view
    assert len(model.relations) == 1  # the dangling reference is skipped
    rel = model.relations[0]
    assert rel.ref_table == "a b" and rel.ref_columns == ("x",)


def test_build_er_model_composite_fk(db):
    db.execute("CREATE TABLE p (a, b, PRIMARY KEY (a, b))")
    db.execute("CREATE TABLE ch (x, y, FOREIGN KEY (x, y) REFERENCES p (a, b) ON DELETE CASCADE)")
    rel = build_er_model(db).relations[0]
    assert rel.columns == ("x", "y") and rel.ref_columns == ("a", "b")
    assert rel.on_delete == "CASCADE"


def _model(edges: list[tuple[str, str]], extra: tuple[str, ...] = ()) -> ErModel:
    names = sorted({n for e in edges for n in e} | set(extra))
    return ErModel([ErTable(n) for n in names],
                   [ErRelation(c, ("x",), p, ("id",)) for c, p in edges])


def test_compute_levels_parents_first_and_cycles():
    levels = compute_levels(_model([("b", "a"), ("c", "b"), ("c", "a"), ("d", "d")]))
    assert levels == {"a": 0, "b": 1, "c": 2}  # self-reference only -> not "related"
    cyclic = compute_levels(_model([("x", "y"), ("y", "x")]))
    assert set(cyclic) == {"x", "y"} and sorted(cyclic.values()) == [0, 1]


def test_auto_layout_places_every_table_without_overlap():
    model = _model([("b", "a"), ("c", "b")], extra=("lonely1", "lonely2", "lonely3"))
    sizes = {t.name: (150.0, 80.0) for t in model.tables}
    pos = auto_layout(model, sizes)
    assert set(pos) == {t.name for t in model.tables}
    assert pos["a"][0] < pos["b"][0] < pos["c"][0]  # parents to the left
    assert pos["lonely1"][0] > pos["c"][0]  # isolated tables on the right
    boxes = [(x, y, x + 150, y + 80) for x, y in pos.values()]
    for i, a in enumerate(boxes):
        for b in boxes[i + 1:]:
            assert a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1]


def test_auto_layout_wraps_long_columns_and_handles_empty():
    model = _model([(f"child{i}", "root") for i in range(10)])
    pos = auto_layout(model, {}, max_per_column=4)
    xs = {round(pos[f"child{i}"][0]) for i in range(10)}
    assert len(xs) == 3  # 10 children wrapped into 3 columns
    assert auto_layout(ErModel(), {}) == {}
