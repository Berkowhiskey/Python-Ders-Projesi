"""Creating views and triggers: SQL generation, validation and a trial compile (no Qt)."""

from __future__ import annotations

import itertools
import sqlite3
from dataclasses import dataclass, field

from app.core import schema
from app.core.database import DatabaseManager
from app.core.utils import quote_identifier, split_sql_statements, statement_keyword

TRIGGER_EVENTS = ("INSERT", "UPDATE", "DELETE")
TABLE_TIMINGS = ("AFTER", "BEFORE")
VIEW_TIMINGS = ("INSTEAD OF",)
_check_ids = itertools.count(1)


@dataclass
class TriggerDef:
    """Definition of a trigger as collected by the Create Trigger dialog."""

    name: str
    table: str
    timing: str = "AFTER"
    event: str = "INSERT"
    update_columns: list[str] = field(default_factory=list)  # UPDATE OF ...; [] = any column
    when: str = ""
    body: str = ""


def build_create_view_sql(name: str, select: str) -> str:
    """Generate the CREATE VIEW statement."""
    return f"CREATE VIEW {quote_identifier(name)} AS\n{select.strip().rstrip(';').rstrip()}"


def build_create_trigger_sql(trigger: TriggerDef) -> str:
    """Generate the CREATE TRIGGER statement."""
    event = trigger.event
    if event == "UPDATE" and trigger.update_columns:
        event += " OF " + ", ".join(quote_identifier(c) for c in trigger.update_columns)
    lines = [f"CREATE TRIGGER {quote_identifier(trigger.name)}",
             f"{trigger.timing} {event} ON {quote_identifier(trigger.table)}"]
    if trigger.when.strip():
        lines.append(f"WHEN {trigger.when.strip()}")
    body = [stmt.sql.rstrip("; \n\t") for stmt in split_sql_statements(trigger.body)]
    lines += ["BEGIN", *(f"    {sql};" for sql in body), "END"]
    return "\n".join(lines)


def validate_view(name: str, select: str) -> str | None:
    """Error code for an incomplete view definition, or None."""
    if not name.strip():
        return "empty_name"
    statements = split_sql_statements(select)
    if not statements:
        return "empty_select"
    if len(statements) > 1 or statement_keyword(statements[0].sql) not in ("SELECT", "WITH",
                                                                          "VALUES"):
        return "one_select"
    return None


def validate_trigger(trigger: TriggerDef) -> str | None:
    """Error code for an incomplete trigger definition, or None."""
    if not trigger.name.strip():
        return "empty_name"
    statements = split_sql_statements(trigger.body)
    if not statements:
        return "empty_body"
    allowed = ("INSERT", "UPDATE", "DELETE", "REPLACE", "SELECT", "WITH")
    if any(statement_keyword(s.sql) not in allowed for s in statements):
        return "body_statements"
    return None


def create_view(db: DatabaseManager, name: str, select: str) -> None:
    """Create a view and make sure it can be read.

    SQLite accepts a view on a missing table or column and only fails when it is used,
    so the view is opened once; an error undoes the creation.
    """
    with db.savepoint():
        db.execute(build_create_view_sql(name, select))
        db.fetchall(f"SELECT * FROM {quote_identifier(name)} LIMIT 0")


def _firing_statement(db: DatabaseManager, trigger: TriggerDef) -> str:
    table = quote_identifier(trigger.table)
    if trigger.event == "INSERT":
        return f"INSERT INTO {table} DEFAULT VALUES"
    if trigger.event == "DELETE":
        return f"DELETE FROM {table}"
    columns = trigger.update_columns or schema.get_writable_columns(db, trigger.table)
    column = quote_identifier(columns[0])
    return f"UPDATE {table} SET {column} = {column}"


def create_trigger(db: DatabaseManager, trigger: TriggerDef) -> None:
    """Create a trigger and make sure its body refers to existing tables and columns.

    SQLite checks the body only when the trigger fires. ``EXPLAIN`` compiles the firing
    statement together with the trigger without changing any data.
    """
    def check() -> None:
        # The text must differ each time: sqlite3 caches compiled statements, and EXPLAIN
        # does not notice that the schema has changed since then.
        db.fetchall(f"EXPLAIN {firing} -- trigger check {next(_check_ids)}")

    firing = _firing_statement(db, trigger)
    try:
        check()
        can_check = True
    except sqlite3.Error:  # e.g. a view without triggers, or another trigger is broken
        can_check = trigger.timing in VIEW_TIMINGS
    with db.savepoint():
        db.execute(build_create_trigger_sql(trigger))
        if can_check:
            check()
