"""Find and replace in the rows of Browse Data (no Qt).

Searches the text of the cells as shown in the grid: numbers match by their digits, NULL
and BLOB cells are skipped. Filters and the sort order of the grid are respected.
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from typing import Any

from app.core import browse
from app.core.browse import ROWID_ALIAS, BrowseQuery
from app.core.database import DatabaseManager
from app.core.progress import ProgressCallback, track
from app.core.utils import quote_identifier

_I_LETTERS = "iıİI"


def compile_search(needle: str, case_sensitive: bool = False) -> re.Pattern[str]:
    """Pattern for plain text; ignoring case treats i, ı, İ and I alike (as filters do)."""
    if case_sensitive:
        return re.compile(re.escape(needle))
    return re.compile("".join(f"[{_I_LETTERS}]" if ch in _I_LETTERS else re.escape(ch)
                              for ch in needle), re.IGNORECASE)


def cell_text(value: Any) -> str | None:
    """The searchable text of a cell, or None (NULL, BLOB)."""
    if value is None or isinstance(value, (bytes, bytearray, memoryview)):
        return None
    return str(value)


def matches(pattern: re.Pattern[str], value: Any) -> bool:
    """True if the cell contains the search text."""
    text = cell_text(value)
    return text is not None and pattern.search(text) is not None


def convert_like(old: Any, text: str) -> Any:
    """Keep numeric types when a numeric cell gets numeric text."""
    if isinstance(old, bool) or not isinstance(old, (int, float)):
        return text
    try:
        return int(text)
    except ValueError:
        try:
            return float(text.replace(",", ".")) if text.count(",") <= 1 else text
        except ValueError:
            return text


def replaced_value(pattern: re.Pattern[str], value: Any, replacement: str) -> Any:
    """The cell value with every match replaced (numbers stay numbers if possible)."""
    return convert_like(value, pattern.sub(lambda _m: replacement, cell_text(value) or ""))


def _rows(db: DatabaseManager, query: BrowseQuery, progress: ProgressCallback | None
          ) -> Iterator[tuple]:
    select, _count, params = browse.build_select(query)
    total = browse.count_rows(db, query) if progress else 0
    return track(db.iter_rows(select, params), total, progress)


def find_cell(
    db: DatabaseManager, query: BrowseQuery, columns: Sequence[int], pattern: re.Pattern[str],
    after: tuple[int, int], backward: bool = False, progress: ProgressCallback | None = None,
) -> tuple[int, int] | None:
    """``(row, column)`` of the next match after (or before) a cell, wrapping around.

    ``columns`` are the grid's column numbers to search in, in ascending order.
    """
    offset = 1 if query.with_rowid else 0
    first = last = before = None
    for number, row in enumerate(_rows(db, query, progress)):
        for column in columns:
            if not matches(pattern, row[column + offset]):
                continue
            cell = (number, column)
            if not backward and cell > after:
                return cell
            first = first or cell
            last = cell
            if cell < after:
                before = cell
        if backward and before and number >= after[0]:
            return before
    return last if backward else first


@dataclass
class ReplacePlan:
    """Changes found by :func:`plan_replace`, not yet written."""

    table: str
    rowid_name: str
    changes: list[tuple[dict[str, Any], dict[str, Any]]] = field(default_factory=list)
    cells: int = 0


def plan_replace(
    db: DatabaseManager, query: BrowseQuery, names: Sequence[str], columns: Sequence[int],
    pattern: re.Pattern[str], replacement: str, progress: ProgressCallback | None = None,
) -> ReplacePlan:
    """Collect the new values of every matching cell without changing anything."""
    if not query.with_rowid and not query.key_columns:
        raise ValueError(f"The rows of {query.table} cannot be edited")
    plan = ReplacePlan(query.table, query.rowid_name)
    offset = 1 if query.with_rowid else 0
    keys = [(name, names.index(name)) for name in query.key_columns]
    for row in _rows(db, query, progress):
        new: dict[str, Any] = {}
        for column in columns:
            value = row[column + offset]
            if matches(pattern, value):
                changed = replaced_value(pattern, value, replacement)
                if changed != value or type(changed) is not type(value):
                    new[names[column]] = changed
        if new:
            key = {ROWID_ALIAS: row[0]} if query.with_rowid \
                else {name: row[index] for name, index in keys}
            plan.changes.append((key, new))
            plan.cells += len(new)
    return plan


def apply_replace(db: DatabaseManager, plan: ReplacePlan) -> int:
    """Write a plan in one step (all or nothing); returns the number of changed cells."""
    statements: dict[tuple[str, ...], list[tuple]] = {}
    for key, new in plan.changes:
        statements.setdefault(tuple(new), []).append((*new.values(), *key.values()))
    if not statements:
        return 0
    where = " AND ".join(
        f"{plan.rowid_name if name == ROWID_ALIAS else quote_identifier(name)} = ?"
        for name in plan.changes[0][0])
    with db.savepoint():
        for names, rows in statements.items():
            assignments = ", ".join(f"{quote_identifier(name)} = ?" for name in names)
            db.executemany(
                f"UPDATE {quote_identifier(plan.table)} SET {assignments} WHERE {where}", rows)
    return plan.cells
