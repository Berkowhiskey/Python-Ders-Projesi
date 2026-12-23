"""Database statistics: file/page information and per-table counts (no Qt)."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from pathlib import Path

from app.core import schema
from app.core.database import DatabaseManager


@dataclass
class TableStats:
    """Numbers for one table."""

    name: str
    rows: int
    columns: int
    indexes: int
    size_bytes: int | None = None  # data + its indexes, only if dbstat is available


@dataclass
class DbStats:
    """Summary of an open database."""

    path: str
    file_size: int
    page_size: int
    page_count: int
    freelist_count: int
    encoding: str
    journal_mode: str
    user_version: int
    sqlite_version: str
    table_count: int
    view_count: int
    index_count: int
    trigger_count: int
    tables: list[TableStats] = field(default_factory=list)

    @property
    def total_rows(self) -> int:
        """Rows in all tables."""
        return sum(t.rows for t in self.tables)

    @property
    def used_bytes(self) -> int:
        """Bytes in pages that hold data (page count minus free pages)."""
        return (self.page_count - self.freelist_count) * self.page_size


def _pragma(db: DatabaseManager, name: str) -> object:
    row = db.fetchone(f"PRAGMA {name}")
    return row[0] if row else None


def object_sizes(db: DatabaseManager) -> dict[str, int] | None:
    """Bytes used by every table/index via the ``dbstat`` table; None if unavailable."""
    try:
        rows = db.fetchall("SELECT name, SUM(pgsize) FROM dbstat GROUP BY name")
    except sqlite3.Error:
        return None
    return {str(name): int(size or 0) for name, size in rows}


def database_stats(db: DatabaseManager) -> DbStats:
    """Collect statistics of the open database."""
    page_size = int(_pragma(db, "page_size") or 0)
    page_count = int(_pragma(db, "page_count") or 0)
    path = db.path
    file_size = path.stat().st_size if path and Path(path).exists() else page_size * page_count
    tables = schema.list_tables(db)
    sizes = object_sizes(db)
    stats = DbStats(
        path=str(path or ":memory:"),
        file_size=file_size,
        page_size=page_size,
        page_count=page_count,
        freelist_count=int(_pragma(db, "freelist_count") or 0),
        encoding=str(_pragma(db, "encoding") or ""),
        journal_mode=str(_pragma(db, "journal_mode") or ""),
        user_version=int(_pragma(db, "user_version") or 0),
        sqlite_version=db.sqlite_version(),
        table_count=len(tables),
        view_count=len(schema.list_views(db)),
        index_count=len(schema.list_indexes(db)),
        trigger_count=len(schema.list_triggers(db)),
    )
    for name in tables:
        indexes = schema.get_indexes(db, name)
        size = None
        if sizes is not None:
            size = sizes.get(name, 0) + sum(sizes.get(i.name, 0) for i in indexes)
        stats.tables.append(TableStats(name, schema.row_count(db, name),
                                       len(schema.get_columns(db, name)), len(indexes), size))
    return stats
