"""Entity-relationship model of a database and an automatic layered layout (no Qt)."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from app.core import schema
from app.core.database import DatabaseManager


@dataclass(frozen=True)
class ErColumn:
    """A column as shown inside a table box."""

    name: str
    type: str = ""
    pk: bool = False
    fk: bool = False
    not_null: bool = False


@dataclass
class ErTable:
    """A table (or view) box."""

    name: str
    columns: list[ErColumn] = field(default_factory=list)
    is_view: bool = False


@dataclass(frozen=True)
class ErRelation:
    """A foreign key: ``table(columns)`` references ``ref_table(ref_columns)``."""

    table: str
    columns: tuple[str, ...]
    ref_table: str
    ref_columns: tuple[str, ...]
    on_delete: str = "NO ACTION"
    on_update: str = "NO ACTION"

    @property
    def is_self(self) -> bool:
        """True for a self-referencing foreign key (e.g. employee -> manager)."""
        return self.table == self.ref_table


@dataclass
class ErModel:
    """Tables and the foreign keys between them."""

    tables: list[ErTable] = field(default_factory=list)
    relations: list[ErRelation] = field(default_factory=list)

    def table(self, name: str) -> ErTable | None:
        """Find a table by name (case-insensitive, like SQLite)."""
        lowered = name.lower()
        return next((t for t in self.tables if t.name.lower() == lowered), None)


def build_er_model(db: DatabaseManager, include_views: bool = False) -> ErModel:
    """Read tables, columns and foreign keys of the open database."""
    model = ErModel()
    for name in schema.list_tables(db):
        fk_columns = {fk.from_column for fk in schema.get_foreign_keys(db, name)}
        columns = [
            ErColumn(c.name, c.type, bool(c.pk), c.name in fk_columns, c.notnull)
            for c in schema.get_columns(db, name)
        ]
        model.tables.append(ErTable(name, columns))
    if include_views:
        for name in schema.list_views(db):
            columns = [ErColumn(c.name, c.type) for c in schema.get_columns(db, name)]
            model.tables.append(ErTable(name, columns, is_view=True))

    for table in [t for t in model.tables if not t.is_view]:
        groups: dict[int, list[schema.ForeignKeyInfo]] = {}
        for fk in schema.get_foreign_keys(db, table.name):
            groups.setdefault(fk.id, []).append(fk)
        for parts in groups.values():
            parts.sort(key=lambda f: f.seq)
            parent = model.table(parts[0].table)
            if parent is None:  # dangling reference: nothing to draw an arrow to
                continue
            ref_columns = [p.to_column for p in parts]
            if any(c is None for c in ref_columns):  # "REFERENCES parent" = its primary key
                pk = [c.name for c in parent.columns if c.pk]
                ref_columns = pk if len(pk) == len(parts) else [c or "" for c in ref_columns]
            model.relations.append(ErRelation(
                table.name, tuple(p.from_column for p in parts), parent.name,
                tuple(str(c) for c in ref_columns), parts[0].on_delete, parts[0].on_update,
            ))
    return model


# ---------------------------------------------------------------------- layout
def compute_levels(model: ErModel) -> dict[str, int]:
    """Column index for every related table: referenced (parent) tables come first.

    A table's level is one more than the highest level of the tables it references.
    Cycles are broken by ignoring the edge that closes them. Tables without any
    relation are not included.
    """
    parents: dict[str, set[str]] = {}
    related: set[str] = set()
    for rel in model.relations:
        if rel.is_self:
            continue
        parents.setdefault(rel.table, set()).add(rel.ref_table)
        related.update((rel.table, rel.ref_table))

    levels: dict[str, int] = {}
    visiting: set[str] = set()

    def level_of(name: str) -> int:
        if name in levels:
            return levels[name]
        visiting.add(name)
        result = 0
        for parent in parents.get(name, ()):
            if parent not in visiting:
                result = max(result, level_of(parent) + 1)
        visiting.discard(name)
        levels[name] = result
        return result

    for name in sorted(related):
        level_of(name)
    return levels


def _order_layers(layers: list[list[str]], neighbours: dict[str, set[str]]) -> None:
    """Reorder tables inside each layer by the barycentre of their neighbours."""
    for _sweep in range(4):
        position = {name: i for layer in layers for i, name in enumerate(layer)}
        for layer in layers:
            keys: dict[str, tuple[float, str]] = {}
            for name in layer:
                linked = [position[n] for n in neighbours.get(name, ()) if n in position]
                keys[name] = (sum(linked) / len(linked) if linked else position[name], name)
            layer.sort(key=keys.__getitem__)
            position.update({name: i for i, name in enumerate(layer)})


def auto_layout(
    model: ErModel,
    sizes: dict[str, tuple[float, float]],
    h_gap: float = 90.0,
    v_gap: float = 40.0,
    max_per_column: int = 6,
) -> dict[str, tuple[float, float]]:
    """Top-left positions for every table box.

    Related tables are placed in columns from left (referenced) to right
    (referencing); long columns are wrapped after ``max_per_column`` boxes.
    Tables without relations are arranged in a grid to the right.
    """
    levels = compute_levels(model)
    names = [t.name for t in model.tables]
    neighbours: dict[str, set[str]] = {}
    for rel in model.relations:
        if not rel.is_self:
            neighbours.setdefault(rel.table, set()).add(rel.ref_table)
            neighbours.setdefault(rel.ref_table, set()).add(rel.table)

    layer_count = max(levels.values(), default=-1) + 1
    layers: list[list[str]] = [[] for _ in range(layer_count)]
    for name in names:
        if name in levels:
            layers[levels[name]].append(name)
    _order_layers(layers, neighbours)

    columns: list[list[str]] = []
    for layer in layers:
        for start in range(0, len(layer), max_per_column):
            columns.append(layer[start:start + max_per_column])
    isolated = [n for n in names if n not in levels]
    if isolated:
        per_column = max(1, math.ceil(math.sqrt(len(isolated))))
        for start in range(0, len(isolated), per_column):
            columns.append(isolated[start:start + per_column])

    def size(name: str) -> tuple[float, float]:
        return sizes.get(name, (160.0, 100.0))

    heights = [sum(size(n)[1] for n in col) + v_gap * (len(col) - 1) for col in columns]
    tallest = max(heights, default=0.0)
    positions: dict[str, tuple[float, float]] = {}
    x = 0.0
    for col, height in zip(columns, heights, strict=True):
        y = (tallest - height) / 2
        for name in col:
            positions[name] = (x, y)
            y += size(name)[1] + v_gap
        x += max(size(n)[0] for n in col) + h_gap
    return positions
