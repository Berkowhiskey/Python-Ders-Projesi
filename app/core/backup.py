"""One-click backup of the open database (no Qt)."""

from __future__ import annotations

import contextlib
import sqlite3
from datetime import datetime
from pathlib import Path

from app.core.database import DatabaseManager


def backup_path(database: Path, now: datetime | None = None) -> Path:
    """Unused file name next to ``database``: ``demo.db`` -> ``demo_yedek_20261228_120000.db``."""
    stamp = (now or datetime.now()).strftime("%Y%m%d_%H%M%S")
    stem = f"{database.stem}_yedek_{stamp}"
    path, n = database.with_name(stem + database.suffix), 2
    while path.exists():
        path = database.with_name(f"{stem}_{n}{database.suffix}")
        n += 1
    return path


def backup_database(db: DatabaseManager, target: Path | None = None) -> Path:
    """Copy the last written state of the open database; returns the new file.

    SQLite's backup API is used, so a WAL file or another program that is writing does
    not lead to a broken copy. Pending (unwritten) changes are not part of the backup:
    a second connection reads the file and does not see them.
    """
    if db.path is None:
        raise ValueError("Only a database file can be backed up")
    path = target or backup_path(db.path)
    if path.exists():
        raise FileExistsError(path)
    source = sqlite3.connect(db.path)
    try:
        copy = sqlite3.connect(path)
        try:
            source.backup(copy)
        finally:
            copy.close()
    except BaseException:
        with contextlib.suppress(OSError):
            path.unlink(missing_ok=True)
        raise
    finally:
        source.close()
    return path
