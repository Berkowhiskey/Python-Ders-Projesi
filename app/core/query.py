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


# ---------------------------------------------------------------------- query plan
PLAN_SCAN, PLAN_INDEX, PLAN_TEMP, PLAN_OTHER = "scan", "index", "temp", "other"


@dataclass
class PlanNode:
    """One row of EXPLAIN QUERY PLAN, with its children."""

    id: int
    parent: int
    detail: str
    children: list[PlanNode] = field(default_factory=list)

    @property
    def kind(self) -> str:
        """Rough category: full scan, index use, temporary b-tree or other."""
        return plan_kind(self.detail)


def plan_kind(detail: str) -> str:
    """Classify a plan line (``SCAN t`` is a full table scan, ``SEARCH … USING INDEX`` …)."""
    upper = detail.upper()
    if "USE TEMP B-TREE" in upper:
        return PLAN_TEMP
    if upper.startswith("SEARCH") or "USING INDEX" in upper or "USING COVERING INDEX" in upper \
            or "USING INTEGER PRIMARY KEY" in upper or "USING PRIMARY KEY" in upper:
        return PLAN_INDEX
    if upper.startswith("SCAN") and "CONSTANT ROW" not in upper:
        return PLAN_SCAN
    return PLAN_OTHER


def statement_at(sql: str, position: int) -> SqlStatement | None:
    """The statement containing ``position`` (or the nearest one before it)."""
    statements = split_sql_statements(sql)
    if not statements:
        return None
    for stmt in statements:
        if stmt.start <= position <= stmt.end:
            return stmt
    before = [s for s in statements if s.end <= position]
    return before[-1] if before else statements[0]


def explain_query_plan(db: DatabaseManager, sql: str,
                       source: str = SOURCE_USER) -> list[PlanNode]:
    """Run ``EXPLAIN QUERY PLAN`` for one statement and return the plan as a tree."""
    statements = split_sql_statements(sql)
    if not statements:
        return []
    rows = db.fetchall("EXPLAIN QUERY PLAN " + statements[0].sql, source=source)
    return build_plan_tree([(int(r[0]), int(r[1]), str(r[-1])) for r in rows])


def build_plan_tree(rows: list[tuple[int, int, str]]) -> list[PlanNode]:
    """Turn ``(id, parent, detail)`` rows into root nodes with nested children."""
    nodes: dict[int, PlanNode] = {}
    roots: list[PlanNode] = []
    for node_id, parent, detail in rows:
        node = PlanNode(node_id, parent, detail)
        nodes[node_id] = node
        holder = nodes.get(parent)
        (holder.children if holder is not None and parent != node_id else roots).append(node)
    return roots
