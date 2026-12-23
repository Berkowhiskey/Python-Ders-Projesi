"""Execute SQL scripts statement by statement (no executescript) and collect results."""

from __future__ import annotations

import sqlite3
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from app.core.database import SOURCE_USER, DatabaseManager
from app.core.utils import (
    SqlStatement,
    is_ddl_statement,
    is_write_statement,
    split_sql_statements,
)

DEFAULT_MAX_ROWS = 50_000


@dataclass
class StatementResult:
    """Outcome of one executed statement."""

    statement: SqlStatement
    columns: list[str] = field(default_factory=list)
    rows: list[tuple] = field(default_factory=list)
    rows_affected: int = -1
    elapsed_ms: float = 0.0
    error: str | None = None
    truncated: bool = False  # more rows than ``max_rows`` were available

    @property
    def returns_rows(self) -> bool:
        """True if the statement produced a result set (even an empty one)."""
        return bool(self.columns)


@dataclass
class ScriptResult:
    """Outcome of a whole script."""

    results: list[StatementResult] = field(default_factory=list)
    elapsed_ms: float = 0.0
    had_write: bool = False
    had_ddl: bool = False

    @property
    def error(self) -> StatementResult | None:
        """The failed statement, if any (execution stops at the first error)."""
        return next((r for r in self.results if r.error), None)

    @property
    def last_with_rows(self) -> StatementResult | None:
        """The last statement that returned a result set (shown in the grid)."""
        return next((r for r in reversed(self.results) if r.returns_rows), None)


def execute_statement(
    db: DatabaseManager, statement: SqlStatement, max_rows: int = DEFAULT_MAX_ROWS,
    source: str = SOURCE_USER,
) -> StatementResult:
    """Execute a single statement and fetch at most ``max_rows`` rows."""
    result = StatementResult(statement=statement)
    start = time.perf_counter()
    try:
        with db.lock:
            cursor = db.execute(statement.sql, source=source)
            if cursor.description:
                result.columns = [d[0] for d in cursor.description]
                result.rows = cursor.fetchmany(max_rows)
                result.truncated = cursor.fetchone() is not None
            else:
                result.rows_affected = cursor.rowcount
    except sqlite3.Error as exc:
        result.error = str(exc)
    result.elapsed_ms = (time.perf_counter() - start) * 1000
    return result


def execute_script(
    db: DatabaseManager,
    sql: str,
    max_rows: int = DEFAULT_MAX_ROWS,
    source: str = SOURCE_USER,
    line_offset: int = 0,
    on_result: Callable[[StatementResult], None] | None = None,
) -> ScriptResult:
    """Split ``sql`` into statements and run them one by one, stopping at the first error.

    ``line_offset`` is added to statement line numbers (used when running a selection).
    """
    script = ScriptResult()
    start = time.perf_counter()
    for stmt in split_sql_statements(sql):
        if line_offset:
            stmt = SqlStatement(stmt.sql, stmt.start, stmt.end, stmt.line + line_offset)
        result = execute_statement(db, stmt, max_rows=max_rows, source=source)
        script.results.append(result)
        if result.error is None:
            script.had_write = script.had_write or is_write_statement(stmt.sql)
            script.had_ddl = script.had_ddl or is_ddl_statement(stmt.sql)
        if on_result is not None:
            on_result(result)
        if result.error:
            break
    script.elapsed_ms = (time.perf_counter() - start) * 1000
    return script
