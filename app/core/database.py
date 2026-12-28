"""DatabaseManager: connection lifecycle, manual transactions, central SQL logging."""

from __future__ import annotations

import contextlib
import itertools
import sqlite3
import threading
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from app.core.utils import (
    fold_text,
    is_ddl_statement,
    is_transaction_statement,
    is_write_statement,
    statement_keyword,
    turkish_sort_key,
)

SOURCE_APP = "app"
SOURCE_USER = "user"
FOLD_FUNCTION = "pydb_fold"  # SQL functions registered on every connection
SORT_FUNCTION = "pydb_sort_key"


class NoDatabaseError(RuntimeError):
    """Raised when an operation needs an open database but none is open."""


@dataclass(frozen=True)
class LogEntry:
    """One executed SQL statement, as shown in the SQL Log panel."""

    sql: str
    source: str  # SOURCE_APP or SOURCE_USER
    timestamp: datetime = field(default_factory=datetime.now)
    error: str | None = None


def _sql_fold(value: Any) -> Any:
    """SQL function: case-folded text, Turkish letters included (other types unchanged)."""
    if isinstance(value, str):
        return fold_text(value)
    return None if isinstance(value, bytes) else value


def _sql_sort_key(value: Any) -> Any:
    """SQL function: key ordering text by the Turkish alphabet (other types unchanged)."""
    return turkish_sort_key(value) if isinstance(value, str) else value


LogListener = Callable[[LogEntry], None]
Listener = Callable[[], None]


class DatabaseManager:
    """Owns the single sqlite3 connection of the application.

    * The connection is opened with ``isolation_level=None``; this class issues
      ``BEGIN`` itself before the first modifying statement, ``COMMIT`` on
      :meth:`commit` (Write Changes) and ``ROLLBACK`` on :meth:`rollback` (Revert).
    * ``conn.in_transaction`` is the single source of truth for "unsaved changes".
    * Every statement goes through :meth:`execute`, which is the only place that logs.
    * All access is serialised with one lock (the connection allows other threads).
    """

    def __init__(self) -> None:
        self._conn: sqlite3.Connection | None = None
        self._path: Path | None = None
        self._lock = threading.RLock()
        self._log_listeners: list[LogListener] = []
        self._schema_listeners: list[Listener] = []
        self._state_listeners: list[Listener] = []
        self._savepoint_ids = itertools.count(1)

    # ------------------------------------------------------------------ listeners
    def add_log_listener(self, callback: LogListener) -> None:
        """Register a callback receiving every :class:`LogEntry`."""
        self._log_listeners.append(callback)

    def add_schema_listener(self, callback: Listener) -> None:
        """Register a callback invoked after DDL, rollback, open and close."""
        self._schema_listeners.append(callback)

    def add_state_listener(self, callback: Listener) -> None:
        """Register a callback invoked whenever the dirty/open state may have changed."""
        self._state_listeners.append(callback)

    def _notify(self, listeners: list[Listener]) -> None:
        for callback in list(listeners):
            callback()

    def _log(self, sql: str, source: str, error: str | None = None) -> None:
        entry = LogEntry(sql=sql.strip(), source=source, error=error)
        for callback in list(self._log_listeners):
            callback(entry)

    # ------------------------------------------------------------------ lifecycle
    @property
    def is_open(self) -> bool:
        """True if a database is currently open."""
        return self._conn is not None

    @property
    def path(self) -> Path | None:
        """Path of the open database file (None if closed or in-memory)."""
        return self._path

    @property
    def lock(self) -> threading.RLock:
        """The lock guarding the connection (for background workers)."""
        return self._lock

    @property
    def connection(self) -> sqlite3.Connection:
        """The raw connection. Prefer :meth:`execute`; never log-bypass writes."""
        if self._conn is None:
            raise NoDatabaseError("No database is open")
        return self._conn

    def open(self, path: str | Path, create: bool = False) -> None:
        """Open an existing database file (or create one if ``create`` is True).

        The new file is checked first: if it cannot be opened, the current database
        stays open.
        """
        target = Path(path)
        if not create and str(path) != ":memory:" and not target.exists():
            raise FileNotFoundError(f"Database file not found: {target}")
        conn = sqlite3.connect(
            str(path), isolation_level=None, check_same_thread=False
        )
        try:
            # Touch the file to validate it is really an SQLite database.
            conn.execute("SELECT count(*) FROM sqlite_master").fetchone()
        except sqlite3.DatabaseError:
            conn.close()
            raise
        conn.create_function(FOLD_FUNCTION, 1, _sql_fold, deterministic=True)
        conn.create_function(SORT_FUNCTION, 1, _sql_sort_key, deterministic=True)
        self.close()
        with self._lock:
            self._conn = conn
            self._path = None if str(path) == ":memory:" else target.resolve()
        self._log(f"-- open {path}", SOURCE_APP)
        self._notify(self._schema_listeners)
        self._notify(self._state_listeners)

    def create(self, path: str | Path) -> None:
        """Create a new empty database file (an existing file is replaced)."""
        target = Path(path)
        if target.exists():
            target.unlink()
        self.open(target, create=True)

    def close(self) -> None:
        """Close the connection, discarding uncommitted changes."""
        if self._conn is None:
            return
        with self._lock:
            with contextlib.suppress(sqlite3.Error):
                if self._conn.in_transaction:
                    self._conn.execute("ROLLBACK")
            self._conn.close()
            self._conn = None
            self._path = None
        self._notify(self._schema_listeners)
        self._notify(self._state_listeners)

    # ------------------------------------------------------------------ transactions
    @property
    def in_transaction(self) -> bool:
        """True if there are uncommitted changes."""
        return self._conn is not None and self._conn.in_transaction

    def begin(self) -> None:
        """Start a transaction unless one is already active."""
        conn = self.connection
        with self._lock:
            if not conn.in_transaction:
                conn.execute("BEGIN")
                self._log("BEGIN", SOURCE_APP)

    def commit(self) -> None:
        """Write Changes: commit the pending transaction (no-op if none)."""
        conn = self.connection
        with self._lock:
            if conn.in_transaction:
                conn.execute("COMMIT")
                self._log("COMMIT", SOURCE_APP)
        self._notify(self._state_listeners)

    def rollback(self) -> None:
        """Revert Changes: roll back the pending transaction (no-op if none)."""
        conn = self.connection
        with self._lock:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
                self._log("ROLLBACK", SOURCE_APP)
        self._notify(self._schema_listeners)
        self._notify(self._state_listeners)

    @contextlib.contextmanager
    def savepoint(self) -> Iterator[None]:
        """Group several statements so they succeed or fail together.

        The outer transaction is started first, so Revert still undoes everything. If it
        did not exist before, a failure ends it again: nothing is left to write or revert.
        """
        name = f"pydb_sp_{next(self._savepoint_ids)}"
        with self._lock:
            started_here = not self.in_transaction
            self.begin()
            self.execute(f"SAVEPOINT {name}")
            try:
                yield
            except BaseException:
                with contextlib.suppress(sqlite3.Error):
                    self.execute(f"ROLLBACK TO {name}")
                    self.execute(f"RELEASE {name}")
                    if started_here:
                        self.execute("ROLLBACK")
                self._notify(self._schema_listeners)
                raise
            else:
                self.execute(f"RELEASE {name}")

    # ------------------------------------------------------------------ execution
    def execute(
        self, sql: str, params: Sequence[Any] | dict = (), source: str = SOURCE_APP
    ) -> sqlite3.Cursor:
        """Execute one statement, logging it and opening a transaction for writes."""
        conn = self.connection
        with self._lock:
            if is_write_statement(sql) and not conn.in_transaction:
                conn.execute("BEGIN")
                self._log("BEGIN", SOURCE_APP)
            try:
                cursor = conn.execute(sql, params)
            except sqlite3.Error as exc:
                self._log(sql, source, error=str(exc))
                self._notify(self._state_listeners)
                raise
            self._log(sql, source)
        keyword = statement_keyword(sql)
        if is_ddl_statement(sql) or keyword == "ROLLBACK":
            self._notify(self._schema_listeners)
        if is_write_statement(sql) or is_transaction_statement(sql):
            self._notify(self._state_listeners)
        return cursor

    def executemany(
        self, sql: str, rows: Iterable[Sequence[Any]], source: str = SOURCE_APP
    ) -> int:
        """Execute a parametrised statement for many rows; returns affected row count."""
        conn = self.connection
        with self._lock:
            if not conn.in_transaction:
                conn.execute("BEGIN")
                self._log("BEGIN", SOURCE_APP)
            try:
                cursor = conn.executemany(sql, rows)
            except sqlite3.Error as exc:
                self._log(sql, source, error=str(exc))
                raise
            self._log(f"{sql}  -- executemany: {cursor.rowcount} rows", source)
        self._notify(self._state_listeners)
        return cursor.rowcount

    def fetchall(
        self, sql: str, params: Sequence[Any] | dict = (), source: str = SOURCE_APP
    ) -> list[tuple]:
        """Execute a query and return all rows."""
        with self._lock:
            return self.execute(sql, params, source).fetchall()

    def fetchone(
        self, sql: str, params: Sequence[Any] | dict = (), source: str = SOURCE_APP
    ) -> tuple | None:
        """Execute a query and return the first row (or None)."""
        with self._lock:
            return self.execute(sql, params, source).fetchone()

    def fetch_with_columns(
        self, sql: str, params: Sequence[Any] | dict = (), source: str = SOURCE_APP
    ) -> tuple[list[str], list[tuple]]:
        """Execute a query and return ``(column_names, rows)``."""
        with self._lock:
            cursor = self.execute(sql, params, source)
            columns = [d[0] for d in cursor.description or ()]
            return columns, cursor.fetchall()

    def iter_rows(
        self, sql: str, params: Sequence[Any] = (), batch_size: int = 1000
    ) -> Iterator[tuple]:
        """Stream query rows in batches from one cursor (never all in memory).

        LIMIT/OFFSET would make SQLite skip all previous rows again for every batch.
        """
        cursor = self.execute(sql, params)
        try:
            while True:
                with self._lock:
                    batch = cursor.fetchmany(batch_size)
                if not batch:
                    return
                yield from batch
        finally:
            cursor.close()  # an unfinished read would keep the table locked

    def interrupt(self) -> None:
        """Abort a running query (safe to call from another thread)."""
        if self._conn is not None:
            self._conn.interrupt()

    # ------------------------------------------------------------------ tools
    def vacuum(self) -> None:
        """Compact the database. Raises if there are pending changes."""
        if self.in_transaction:
            raise sqlite3.OperationalError("cannot VACUUM with pending changes")
        self.execute("VACUUM")

    def integrity_check(self) -> list[str]:
        """Run PRAGMA integrity_check; returns ['ok'] for a healthy database."""
        return [row[0] for row in self.fetchall("PRAGMA integrity_check")]

    def foreign_key_check(self) -> list[tuple]:
        """Run PRAGMA foreign_key_check; rows are (table, rowid, parent, fkid)."""
        return self.fetchall("PRAGMA foreign_key_check")

    def sqlite_version(self) -> str:
        """Version string of the SQLite library in use."""
        return sqlite3.sqlite_version
