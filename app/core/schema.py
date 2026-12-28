"""Schema introspection: tables, views, indexes, triggers, columns, foreign keys."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.core.database import DatabaseManager
from app.core.utils import quote_identifier, strip_comments

OBJECT_TYPES = ("table", "view", "index", "trigger")


@dataclass(frozen=True)
class SchemaObject:
    """A row of sqlite_master."""

    type: str
    name: str
    tbl_name: str
    sql: str | None


@dataclass(frozen=True)
class ColumnInfo:
    """A column as reported by PRAGMA table_xinfo."""

    cid: int
    name: str
    type: str
    notnull: bool
    default: str | None  # raw SQL default expression
    pk: int  # 1-based position in the primary key, 0 if not part of it
    generated: bool = False  # GENERATED ALWAYS AS (...): readable, never written


@dataclass(frozen=True)
class ForeignKeyInfo:
    """One column mapping of a foreign key (PRAGMA foreign_key_list)."""

    id: int
    seq: int
    table: str  # referenced (parent) table
    from_column: str
    to_column: str | None
    on_update: str
    on_delete: str


@dataclass(frozen=True)
class IndexInfo:
    """An index with its columns."""

    name: str
    table: str
    unique: bool
    origin: str  # 'c' = CREATE INDEX, 'u' = UNIQUE constraint, 'pk' = primary key
    columns: list[str] = field(default_factory=list)
    sql: str | None = None


def list_objects(db: DatabaseManager, include_internal: bool = False) -> list[SchemaObject]:
    """Return all schema objects ordered by type and name."""
    rows = db.fetchall(
        "SELECT type, name, tbl_name, sql FROM sqlite_master "
        "WHERE type IN ('table', 'view', 'index', 'trigger') ORDER BY type, name"
    )
    objects = [SchemaObject(*row) for row in rows]
    if not include_internal:
        objects = [o for o in objects if not o.name.startswith("sqlite_")]
    return objects


def _names(db: DatabaseManager, obj_type: str) -> list[str]:
    return [o.name for o in list_objects(db) if o.type == obj_type]


def list_tables(db: DatabaseManager) -> list[str]:
    """Names of user tables."""
    return _names(db, "table")


def is_virtual(sql: str | None) -> bool:
    """True for the CREATE statement of a virtual table (FTS, R-Tree, ...)."""
    return bool(re.match(r"CREATE\s+VIRTUAL\s+TABLE\b", strip_comments(sql or "").strip(),
                         re.IGNORECASE))


def shadow_tables(db: DatabaseManager) -> set[str]:
    """Internal tables behind virtual tables, such as ``docs_data`` of an FTS table.

    SQLite creates and fills them itself, so they must not be created by hand.
    """
    virtual = [o.name for o in list_objects(db) if o.type == "table" and is_virtual(o.sql)]
    if not virtual:
        return set()
    suffixes = ("data", "idx", "content", "docsize", "config",  # FTS5
                "segments", "segdir", "stat",  # FTS3/4 (and content, docsize)
                "node", "parent", "rowid")  # R-Tree
    candidates = {f"{name}_{suffix}".lower() for name in virtual for suffix in suffixes}
    return {name for name in list_tables(db) if name.lower() in candidates}


def list_views(db: DatabaseManager) -> list[str]:
    """Names of views."""
    return _names(db, "view")


def list_indexes(db: DatabaseManager) -> list[str]:
    """Names of explicitly created indexes (auto-indexes excluded)."""
    return _names(db, "index")


def list_triggers(db: DatabaseManager) -> list[str]:
    """Names of triggers."""
    return _names(db, "trigger")


def object_type(db: DatabaseManager, name: str) -> str | None:
    """Return 'table', 'view', 'index' or 'trigger' for ``name`` (None if missing)."""
    row = db.fetchone("SELECT type FROM sqlite_master WHERE name = ?", (name,))
    return row[0] if row else None


def get_create_sql(db: DatabaseManager, name: str) -> str | None:
    """The CREATE statement stored for an object."""
    row = db.fetchone("SELECT sql FROM sqlite_master WHERE name = ?", (name,))
    return row[0] if row else None


def get_columns(db: DatabaseManager, table: str) -> list[ColumnInfo]:
    """Columns of a table or view, exactly those that ``SELECT *`` returns."""
    rows = db.fetchall(  # hidden: 1 = virtual table internals, 2 and 3 = generated columns
        "SELECT cid, name, type, \"notnull\", dflt_value, pk, hidden "
        "FROM pragma_table_xinfo(?) WHERE hidden <> 1",
        (table,),
    )
    return [ColumnInfo(r[0], r[1], r[2] or "", bool(r[3]), r[4], r[5], r[6] in (2, 3))
            for r in rows]


def get_column_names(db: DatabaseManager, table: str) -> list[str]:
    """Column names of a table or view."""
    return [c.name for c in get_columns(db, table)]


def get_writable_columns(db: DatabaseManager, table: str) -> list[str]:
    """Column names that accept values (generated columns are left out)."""
    return [c.name for c in get_columns(db, table) if not c.generated]


def get_primary_key(db: DatabaseManager, table: str) -> list[str]:
    """Primary key column names in key order (empty if none)."""
    cols = [c for c in get_columns(db, table) if c.pk]
    return [c.name for c in sorted(cols, key=lambda c: c.pk)]


def get_foreign_keys(db: DatabaseManager, table: str) -> list[ForeignKeyInfo]:
    """Foreign keys declared on ``table``."""
    rows = db.fetchall(
        'SELECT id, seq, "table", "from", "to", on_update, on_delete '
        "FROM pragma_foreign_key_list(?)",
        (table,),
    )
    return [ForeignKeyInfo(*r) for r in rows]


def get_indexes(db: DatabaseManager, table: str) -> list[IndexInfo]:
    """All indexes of a table, including automatic ones."""
    result = []
    for _seq, name, unique, origin, _partial in db.fetchall(
        "SELECT seq, name, \"unique\", origin, partial FROM pragma_index_list(?)", (table,)
    ):
        columns = [
            r[0] if r[0] is not None else "<expr>"
            for r in db.fetchall("SELECT name FROM pragma_index_info(?) ORDER BY seqno", (name,))
        ]
        result.append(
            IndexInfo(name, table, bool(unique), origin, columns, get_create_sql(db, name))
        )
    return result


def is_without_rowid(db: DatabaseManager, table: str) -> bool:
    """True if the table was created WITHOUT ROWID."""
    sql = get_create_sql(db, table) or ""
    return bool(re.search(r"\)\s*(?:STRICT\s*,\s*)?WITHOUT\s+ROWID\b", strip_comments(sql),
                          re.IGNORECASE))


def rowid_name(db: DatabaseManager, table: str) -> str | None:
    """A name that really means the rowid of ``table``.

    A user column called "rowid" hides the built-in one, so the first of SQLite's three
    names that is not a column is used (None if there is no usable name).
    """
    if is_without_rowid(db, table):
        return None
    taken = {name.lower() for name in get_column_names(db, table)}
    return next((name for name in ("rowid", "_rowid_", "oid") if name not in taken), None)


def has_autoincrement(db: DatabaseManager, table: str) -> bool:
    """True if the table's CREATE statement uses AUTOINCREMENT."""
    sql = strip_comments(get_create_sql(db, table) or "")
    return bool(re.search(r"\bAUTOINCREMENT\b", sql, re.IGNORECASE))


def row_count(db: DatabaseManager, table: str) -> int:
    """Number of rows in a table or view."""
    row = db.fetchone(f"SELECT COUNT(*) FROM {quote_identifier(table)}")
    return int(row[0]) if row else 0


def get_schema_map(db: DatabaseManager) -> dict[str, list[ColumnInfo]]:
    """Map of every table and view name to its columns (for trees and completion)."""
    return {
        o.name: get_columns(db, o.name)
        for o in list_objects(db)
        if o.type in ("table", "view")
    }
