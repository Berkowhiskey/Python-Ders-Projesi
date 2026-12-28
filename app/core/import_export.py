"""CSV and SQL dump import / export."""

from __future__ import annotations

import csv
import re
import sqlite3
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from app.core import schema
from app.core.database import DatabaseManager
from app.core.utils import (
    is_transaction_statement,
    quote_identifier,
    split_sql_statements,
    sql_literal,
)

CSV_ENCODINGS = ["utf-8", "utf-8-sig", "cp1254", "latin-1"]
_INT = re.compile(r"[+-]?\d+")
_REAL = re.compile(r"[+-]?(\d+\.\d*|\.\d+|\d+)([eE][+-]?\d+)?")
# "0532…" and "+90…" look like numbers but are identifiers (phone, postal code…).
_IDENTIFIER_LIKE = re.compile(r"\+\d.*|-?0\d.*")
_MAX_INT = 2**63 - 1
BATCH_SIZE = 1000

ProgressCallback = Callable[[int], None]


@dataclass
class CsvOptions:
    """How a CSV file is read or written."""

    delimiter: str = ","
    quotechar: str = '"'
    encoding: str = "utf-8"
    has_header: bool = True
    empty_as_null: bool = False


class DumpImportError(RuntimeError):
    """A statement of an SQL dump failed; carries its position."""

    def __init__(self, message: str, index: int, line: int, sql: str) -> None:
        super().__init__(message)
        self.index = index
        self.line = line
        self.sql = sql


# ---------------------------------------------------------------------- CSV import
def _reader(handle, options: CsvOptions):
    quoting = csv.QUOTE_MINIMAL if options.quotechar else csv.QUOTE_NONE
    return csv.reader(
        handle,
        delimiter=options.delimiter or ",",
        quotechar=options.quotechar or None,
        quoting=quoting,
    )


def _header_names(first_row: Sequence[str], width: int, has_header: bool) -> list[str]:
    names: list[str] = []
    for i in range(width):
        raw = first_row[i].strip() if has_header and i < len(first_row) else ""
        name = raw or f"field{i + 1}"
        base, n = name, 2
        while name.lower() in (x.lower() for x in names):
            name = f"{base}_{n}"
            n += 1
        names.append(name)
    return names


def read_csv_preview(
    path: str | Path, options: CsvOptions, limit: int = 50
) -> tuple[list[str], list[list[str]]]:
    """Read the first ``limit`` data rows: ``(column_names, rows)``."""
    rows: list[list[str]] = []
    with open(path, newline="", encoding=options.encoding) as handle:
        reader = _reader(handle, options)
        first = next(reader, None)
        if first is None:
            return [], []
        if not options.has_header:
            rows.append(first)
        for row in reader:
            if len(rows) >= limit:
                break
            rows.append(row)
    width = max([len(first)] + [len(r) for r in rows])
    return _header_names(first, width, options.has_header), rows


def _value_kind(value: str) -> str:
    """INTEGER / REAL only if storing ``value`` as a number loses nothing."""
    if _IDENTIFIER_LIKE.fullmatch(value):
        return "TEXT"
    if _INT.fullmatch(value):
        return "INTEGER" if abs(int(value)) <= _MAX_INT else "TEXT"
    return "REAL" if _REAL.fullmatch(value) else "TEXT"


def infer_column_types(rows: Iterable[Sequence[str]], width: int) -> list[str]:
    """Guess INTEGER / REAL / TEXT per column.

    Values with a leading zero or plus sign (phone numbers, postal codes) and integers
    that do not fit into 64 bits make the column TEXT, so no digit is lost.
    """
    kinds = ["INTEGER"] * width
    seen = [False] * width
    for row in rows:
        for i in range(width):
            value = row[i].strip() if i < len(row) else ""
            if value == "":
                continue
            seen[i] = True
            if kinds[i] == "TEXT":
                continue
            kind = _value_kind(value)
            if kind != "INTEGER":
                kinds[i] = kind
    return [k if s else "TEXT" for k, s in zip(kinds, seen, strict=True)]


def _infer_file_types(path: str | Path, options: CsvOptions, width: int) -> list[str]:
    """Column types from every row: a leading zero may first appear late in the file."""
    with open(path, newline="", encoding=options.encoding) as handle:
        reader = _reader(handle, options)
        if options.has_header:
            next(reader, None)
        return infer_column_types(reader, width)


def import_csv(
    db: DatabaseManager,
    path: str | Path,
    table: str,
    options: CsvOptions,
    create_table: bool = True,
    column_names: Sequence[str] | None = None,
    column_types: Sequence[str] | None = None,
    progress: ProgressCallback | None = None,
) -> int:
    """Import a CSV file into a new or existing table; returns the number of rows.

    Runs inside a savepoint of the pending transaction (Revert undoes the import).
    """
    names, _sample = read_csv_preview(path, options, limit=500)
    if not names:
        return 0
    if column_names:
        names = list(column_names)
    if create_table:
        types = list(column_types or _infer_file_types(path, options, len(names)))
        cols = ", ".join(f"{quote_identifier(n)} {t}" for n, t in zip(names, types, strict=True))
        target_cols = names
    else:
        target_cols = schema.get_writable_columns(db, table)
        if not target_cols:
            raise ValueError(f"Table not found: {table}")
        target_cols = target_cols[: len(names)]
    width = len(target_cols)
    insert = (
        f"INSERT INTO {quote_identifier(table)} "
        f"({', '.join(quote_identifier(c) for c in target_cols)}) "
        f"VALUES ({', '.join('?' for _ in target_cols)})"
    )

    def convert(row: list[str]) -> list[Any]:
        values: list[Any] = list(row[:width]) + [None] * (width - len(row))
        if options.empty_as_null:
            values = [None if v == "" else v for v in values]
        return values

    total = 0
    with db.savepoint():
        if create_table:
            db.execute(f"CREATE TABLE {quote_identifier(table)} ({cols})")
        with open(path, newline="", encoding=options.encoding) as handle:
            reader = _reader(handle, options)
            if options.has_header:
                next(reader, None)
            batch: list[list[Any]] = []
            for row in reader:
                if not row:
                    continue
                batch.append(convert(row))
                if len(batch) >= BATCH_SIZE:
                    total += db.executemany(insert, batch)
                    batch = []
                    if progress:
                        progress(total)
            if batch:
                total += db.executemany(insert, batch)
    if progress:
        progress(total)
    return total


# ---------------------------------------------------------------------- CSV export
def _csv_value(value: Any) -> Any:
    if value is None:
        return ""
    if isinstance(value, (bytes, bytearray, memoryview)):
        return bytes(value).hex()
    return value


def write_csv(
    path: str | Path,
    columns: Sequence[str],
    rows: Iterable[Sequence[Any]],
    options: CsvOptions,
    newline: str = "\r\n",
) -> int:
    """Write rows to a CSV file; returns the number of data rows written."""
    count = 0
    quoting = csv.QUOTE_MINIMAL if options.quotechar else csv.QUOTE_NONE
    with open(path, "w", newline="", encoding=options.encoding) as handle:
        writer = csv.writer(
            handle,
            delimiter=options.delimiter or ",",
            quotechar=options.quotechar or None,
            quoting=quoting,
            escapechar=None if options.quotechar else "\\",
            lineterminator=newline,
        )
        if options.has_header:
            writer.writerow(columns)
        for row in rows:
            writer.writerow([_csv_value(v) for v in row])
            count += 1
    return count


def export_table_csv(
    db: DatabaseManager, table: str, path: str | Path, options: CsvOptions
) -> int:
    """Export a whole table or view to CSV (streamed in batches)."""
    columns = schema.get_column_names(db, table)
    rows = db.iter_rows(f"SELECT * FROM {quote_identifier(table)}")
    return write_csv(path, columns, rows, options)


# ---------------------------------------------------------------------- SQL dump
def _is_fts(sql: str | None) -> bool:
    return schema.is_virtual(sql) and bool(re.search(r"\bUSING\s+fts[345]\b", sql or "",
                                                     re.IGNORECASE))


def _is_contentless_fts(sql: str | None) -> bool:
    """FTS tables with ``content=''`` keep only the index: there is no text to export."""
    return _is_fts(sql) and bool(re.search(r"""\bcontent\s*=\s*(''|"")""", sql or "",
                                           re.IGNORECASE))


def export_sql_dump(
    db: DatabaseManager,
    path: str | Path,
    tables: Sequence[str] | None = None,
    include_data: bool = True,
    include_schema: bool = True,
    include_other_objects: bool = True,
) -> int:
    """Write an SQL dump; returns the number of INSERT statements written.

    ``tables=None`` exports every table. Views/indexes/triggers belonging to the
    exported tables are added when ``include_other_objects`` is True.
    """
    objects = schema.list_objects(db)
    shadow = schema.shadow_tables(db)
    all_tables = [o for o in objects if o.type == "table" and o.name not in shadow]
    selected = [o for o in all_tables if tables is None or o.name in tables]
    selected_names = {o.name for o in selected}
    inserts = 0
    with open(path, "w", encoding="utf-8", newline="\n") as out:
        out.write(f"-- PyDB Browser SQL dump, {datetime.now():%Y-%m-%d %H:%M:%S}\n")
        out.write("BEGIN TRANSACTION;\n")
        for obj in selected:
            if include_schema and obj.sql:
                out.write(f"{obj.sql};\n")
            if include_data and not _is_contentless_fts(obj.sql):
                columns = schema.get_writable_columns(db, obj.name)
                col_list = ", ".join(quote_identifier(c) for c in columns)
                if _is_fts(obj.sql):  # other tables may refer to FTS rows by rowid
                    col_list = "rowid, " + col_list
                head = f"INSERT INTO {quote_identifier(obj.name)} ({col_list}) VALUES ("
                for row in db.iter_rows(f"SELECT {col_list} FROM {quote_identifier(obj.name)}"):
                    out.write(head + ",".join(sql_literal(v) for v in row) + ");\n")
                    inserts += 1
        if include_schema and include_other_objects:
            for obj in objects:
                if obj.type in ("index", "trigger") and obj.sql and obj.tbl_name in selected_names:
                    out.write(f"{obj.sql};\n")
            if tables is None:
                for obj in objects:
                    if obj.type == "view" and obj.sql:
                        out.write(f"{obj.sql};\n")
        out.write("COMMIT;\n")
    return inserts


def import_sql_dump(
    db: DatabaseManager,
    path: str | Path,
    encoding: str = "utf-8",
    progress: ProgressCallback | None = None,
) -> int:
    """Execute an SQL file statement by statement inside one savepoint.

    ``executescript()`` is deliberately not used: transaction statements found in
    the dump (BEGIN/COMMIT/...) are skipped so the import stays revertible.
    Raises :class:`DumpImportError` (after undoing the whole import) on failure.
    """
    text = Path(path).read_text(encoding=encoding)
    executed = 0
    with db.savepoint():
        for index, stmt in enumerate(split_sql_statements(text)):
            if is_transaction_statement(stmt.sql):
                continue
            try:
                db.execute(stmt.sql)
            except sqlite3.Error as exc:
                raise DumpImportError(str(exc), index, stmt.line, stmt.sql) from exc
            executed += 1
            if progress and executed % 500 == 0:
                progress(executed)
    return executed
