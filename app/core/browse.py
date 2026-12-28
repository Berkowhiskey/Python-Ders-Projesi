"""Browse Data helpers: filter expressions, paged SELECT building and row editing."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from app.core import schema
from app.core.database import FOLD_FUNCTION, SORT_FUNCTION, DatabaseManager
from app.core.utils import fold_text, quote_identifier

ROWID_ALIAS = "_rowid_"
_NUMBER = re.compile(r"[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?")
_LEADING_ZERO = re.compile(r"[+-]?0\d.*")  # "0532…": a code, not a number
_OPERATORS = ("<>", "!=", ">=", "<=", "=", ">", "<")


def _coerce(value: str) -> Any:
    """Turn numeric filter text into int/float so comparisons are numeric."""
    text = value.strip()
    if _NUMBER.fullmatch(text) and not _LEADING_ZERO.fullmatch(text):
        try:
            return int(text)
        except ValueError:
            return float(text)
    return text


def parse_filter(column: str, expression: str) -> tuple[str, list[Any]] | None:
    """Convert a filter-row expression into an SQL condition and its parameters.

    Supported forms (DB4S-like):
      ``>10``, ``>=10``, ``<5``, ``<=5``, ``=x``, ``<>x`` / ``!=x`` -> comparison
      ``10~20``                -> BETWEEN 10 AND 20
      ``NULL`` / ``NOT NULL``  -> IS NULL / IS NOT NULL
      ``=''`` / ``''``         -> empty string
      ``abc``                  -> LIKE '%abc%' (``%`` is a wildcard, ``_`` is a normal letter)
    Returns None for an empty expression.
    """
    expr = expression.strip()
    if not expr:
        return None
    col = quote_identifier(column)
    upper = expr.upper()
    if upper in ("NULL", "=NULL", "IS NULL"):
        return f"{col} IS NULL", []
    if upper in ("NOT NULL", "!=NULL", "<>NULL", "IS NOT NULL"):
        return f"{col} IS NOT NULL", []
    if expr in ("''", "=''"):
        return f"{col} = ''", []
    for op in _OPERATORS:
        if expr.startswith(op):
            value = expr[len(op) :].strip()
            if not value:
                return None
            sql_op = "<>" if op == "!=" else op
            return f"{col} {sql_op} ?", [_coerce(value)]
    if "~" in expr:
        low, high = (part.strip() for part in expr.split("~", 1))
        if low and high:
            return f"{col} BETWEEN ? AND ?", [_coerce(low), _coerce(high)]
    return _contains(col, expr)


def _contains(col: str, text: str) -> tuple[str, list[Any]]:
    """LIKE condition for plain filter text; only ``%`` acts as a wildcard.

    LIKE itself ignores case for ASCII letters only, so text with Turkish (or other
    non-ASCII) letters or any kind of i is compared case-folded on both sides.
    """
    if not text.isascii() or "i" in text.lower():
        col, text = f"{FOLD_FUNCTION}({col})", fold_text(text)
    pattern = text if "%" in text else f"%{text}%"
    escaped = pattern.replace("\\", "\\\\").replace("_", "\\_")
    escape = " ESCAPE '\\'" if escaped != pattern else ""
    return f"{col} LIKE ?{escape}", [escaped]


@dataclass
class BrowseQuery:
    """Description of what the Browse Data grid shows."""

    table: str
    filters: dict[str, str] = field(default_factory=dict)  # column -> filter expression
    sort: list[tuple[str, str]] = field(default_factory=list)  # (column, 'ASC'|'DESC')
    key_columns: list[str] = field(default_factory=list)  # [] -> rowid, else PK columns
    with_rowid: bool = True  # False for views / WITHOUT ROWID tables
    rowid_name: str = "rowid"  # another name if a user column is called "rowid"
    text_columns: set[str] = field(default_factory=set)  # sorted by the Turkish alphabet


def build_where(filters: dict[str, str]) -> tuple[str, list[Any]]:
    """Build a WHERE clause (including the keyword, or '') from column filters."""
    conditions, params = [], []
    for column, expression in filters.items():
        parsed = parse_filter(column, expression)
        if parsed:
            conditions.append(parsed[0])
            params.extend(parsed[1])
    if not conditions:
        return "", []
    return " WHERE " + " AND ".join(conditions), params


def build_select(query: BrowseQuery) -> tuple[str, str, list[Any]]:
    """Return ``(select_sql, count_sql, params)``; append ``LIMIT ? OFFSET ?`` to page."""
    table = quote_identifier(query.table)
    where, params = build_where(query.filters)
    columns = f"{query.rowid_name} AS {ROWID_ALIAS}, *" if query.with_rowid else "*"
    select = f"SELECT {columns} FROM {table}{where}"
    if query.sort:
        select += " ORDER BY " + ", ".join(_order_terms(query))
    count = f"SELECT COUNT(*) FROM {table}{where}"
    return select, count, params


def next_sort(sort: list[tuple[str, str]], column: str,
              extend: bool = False) -> list[tuple[str, str]]:
    """The sort after a click on a column title.

    A plain click sorts by that column only and reverses the order the next time.
    ``extend`` (Shift+click) keeps the other columns: the column is added as the last
    key, then reversed, then removed again.
    """
    current = dict(sort).get(column)
    if not extend:
        return [(column, "DESC" if len(sort) == 1 and current == "ASC" else "ASC")]
    if current is None:
        return [*sort, (column, "ASC")]
    if current == "ASC":
        return [(c, "DESC" if c == column else o) for c, o in sort]
    return [s for s in sort if s[0] != column]


def _order_terms(query: BrowseQuery) -> list[str]:
    """ORDER BY terms; the row identity comes last so that paging never repeats a row."""
    terms, direction = [], "ASC"
    for col, order in query.sort:
        name = quote_identifier(col)
        direction = "DESC" if order.upper() == "DESC" else "ASC"
        if col in query.text_columns:
            terms.append(f"{SORT_FUNCTION}({name}) {direction}")
        terms.append(f"{name} {direction}")
    if query.with_rowid:
        terms.append(f"{query.rowid_name} {direction}")
    else:
        terms.extend(f"{quote_identifier(c)} {direction}" for c in query.key_columns)
    return terms


def _is_text_type(declared: str) -> bool:
    """TEXT affinity, or no declared type at all (SQLite may store text there)."""
    upper = declared.upper()
    return not upper or ("INT" not in upper and any(x in upper for x in ("CHAR", "CLOB", "TEXT")))


def make_browse_query(db: DatabaseManager, table: str) -> BrowseQuery:
    """Create a BrowseQuery with the right row-identity strategy for ``table``."""
    text_columns = {c.name for c in schema.get_columns(db, table) if _is_text_type(c.type)}
    if schema.object_type(db, table) == "view":
        return BrowseQuery(table=table, with_rowid=False, text_columns=text_columns)
    if schema.is_without_rowid(db, table):
        return BrowseQuery(table=table, with_rowid=False,
                           key_columns=schema.get_primary_key(db, table),
                           text_columns=text_columns)
    rowid = schema.rowid_name(db, table)
    if rowid is None:  # every rowid name is hidden by a column: rows cannot be identified
        return BrowseQuery(table=table, with_rowid=False, text_columns=text_columns)
    return BrowseQuery(table=table, rowid_name=rowid, text_columns=text_columns)


def fetch_page(
    db: DatabaseManager, query: BrowseQuery, offset: int, limit: int
) -> tuple[list[str], list[tuple]]:
    """Fetch one page of rows: ``(column_names, rows)``."""
    select, _count, params = build_select(query)
    return db.fetch_with_columns(f"{select} LIMIT ? OFFSET ?", (*params, limit, offset))


def count_rows(db: DatabaseManager, query: BrowseQuery) -> int:
    """Total number of rows matching the query's filters."""
    _select, count, params = build_select(query)
    row = db.fetchone(count, params)
    return int(row[0]) if row else 0


def _where_key(key: dict[str, Any], rowid_name: str = "rowid") -> tuple[str, list[Any]]:
    if not key:
        raise ValueError("Empty row key")
    parts, params = [], []
    for column, value in key.items():
        name = rowid_name if column == ROWID_ALIAS else quote_identifier(column)
        if value is None:
            parts.append(f"{name} IS NULL")
        else:
            parts.append(f"{name} = ?")
            params.append(value)
    return " AND ".join(parts), params


def update_cell(
    db: DatabaseManager, table: str, key: dict[str, Any], column: str, value: Any,
    rowid_name: str = "rowid",
) -> int:
    """Set one cell. ``key`` is ``{'_rowid_': n}`` or the primary key values."""
    where, params = _where_key(key, rowid_name)
    cursor = db.execute(
        f"UPDATE {quote_identifier(table)} SET {quote_identifier(column)} = ? WHERE {where}",
        (value, *params),
    )
    return cursor.rowcount


def fetch_row(
    db: DatabaseManager, table: str, key: dict[str, Any], with_rowid: bool = True,
    rowid_name: str = "rowid",
) -> tuple | None:
    """Re-read one row (same column layout as :func:`fetch_page`)."""
    where, params = _where_key(key, rowid_name)
    columns = f"{rowid_name} AS {ROWID_ALIAS}, *" if with_rowid else "*"
    return db.fetchone(f"SELECT {columns} FROM {quote_identifier(table)} WHERE {where}", params)


def _placeholder_value(column: schema.ColumnInfo) -> Any:
    type_upper = column.type.upper()
    if any(t in type_upper for t in ("INT", "REAL", "FLOA", "DOUB", "NUM", "DEC", "BOOL")):
        return 0
    return ""


def insert_row(db: DatabaseManager, table: str) -> int | None:
    """Insert a new row with default values; returns its rowid.

    NOT NULL columns without a default receive 0 or '' (depending on type) so the
    insert does not fail, like DB4S does.
    """
    columns = schema.get_columns(db, table)
    required = [
        c for c in columns
        if c.notnull and c.default is None and not c.generated
        and not (c.pk and c.type.upper() == "INTEGER" and len([x for x in columns if x.pk]) == 1)
    ]
    table_q = quote_identifier(table)
    if required:
        names = ", ".join(quote_identifier(c.name) for c in required)
        marks = ", ".join("?" for _ in required)
        values = [_placeholder_value(c) for c in required]
        cursor = db.execute(f"INSERT INTO {table_q} ({names}) VALUES ({marks})", values)
    else:
        cursor = db.execute(f"INSERT INTO {table_q} DEFAULT VALUES")
    return cursor.lastrowid


def delete_rows(db: DatabaseManager, table: str, keys: Sequence[dict[str, Any]],
                rowid_name: str = "rowid") -> int:
    """Delete rows identified by their keys; returns the number of deleted rows."""
    deleted = 0
    with db.savepoint():
        for key in keys:
            where, params = _where_key(key, rowid_name)
            deleted += db.execute(
                f"DELETE FROM {quote_identifier(table)} WHERE {where}", params
            ).rowcount
    return deleted
