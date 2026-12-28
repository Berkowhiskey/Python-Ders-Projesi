"""Extra export formats (JSON, Markdown, HTML, INSERT statements) and JSON import."""

from __future__ import annotations

import base64
import html
import json
from collections.abc import Iterable, Iterator, Sequence
from pathlib import Path
from typing import Any

from app.core import schema
from app.core.database import DatabaseManager
from app.core.progress import ProgressCallback, replace_when_done, track
from app.core.utils import quote_identifier, sql_literal

FORMAT_JSON, FORMAT_MARKDOWN, FORMAT_HTML = "json", "markdown", "html"
FORMAT_SUFFIX = {FORMAT_JSON: ".json", FORMAT_MARKDOWN: ".md", FORMAT_HTML: ".html"}


class JsonImportError(ValueError):
    """The JSON file does not contain importable records."""


# ---------------------------------------------------------------------- value helpers
def _is_blob(value: Any) -> bool:
    return isinstance(value, (bytes, bytearray, memoryview))


def json_value(value: Any) -> Any:
    """A JSON-serialisable form of a cell value (BLOBs become base64 text)."""
    if _is_blob(value):
        return base64.b64encode(bytes(value)).decode("ascii")
    return value


def text_value(value: Any, null_text: str = "NULL") -> str:
    """Human-readable cell text for Markdown/HTML (BLOBs are summarised, never dumped)."""
    if value is None:
        return null_text
    if _is_blob(value):
        return f"BLOB ({len(value)} bytes)"
    return str(value)


# ---------------------------------------------------------------------- generators
def json_chunks(columns: Sequence[str], rows: Iterable[Sequence[Any]],
                indent: int = 2) -> Iterator[str]:
    """Pieces of a JSON array of objects (streamed, rows are never all in memory)."""
    yield "["
    pad = "\n" + " " * indent if indent else ""
    first = True
    for row in rows:
        record = {c: json_value(v) for c, v in zip(columns, row, strict=False)}
        yield ("" if first else ",") + pad + json.dumps(record, ensure_ascii=False)
        first = False
    yield ("\n" if not first and indent else "") + "]\n"


def markdown_lines(columns: Sequence[str], rows: Iterable[Sequence[Any]],
                   null_text: str = "NULL") -> Iterator[str]:
    """Lines of a GitHub-flavoured Markdown table."""

    def cell(text: str) -> str:
        return text.replace("\\", "\\\\").replace("|", "\\|").replace("\r", "") \
                   .replace("\n", "<br>")

    yield "| " + " | ".join(cell(c) for c in columns) + " |"
    yield "|" + "|".join(" --- " for _ in columns) + "|"
    for row in rows:
        yield "| " + " | ".join(cell(text_value(v, null_text)) for v in row) + " |"


def html_lines(columns: Sequence[str], rows: Iterable[Sequence[Any]], title: str = "",
               null_text: str = "NULL") -> Iterator[str]:
    """Lines of a standalone HTML document with one styled table."""
    esc = html.escape
    yield "<!DOCTYPE html>"
    yield '<html lang="tr"><head><meta charset="utf-8">'
    yield f"<title>{esc(title)}</title>"
    yield ("<style>body{font-family:Segoe UI,Arial,sans-serif;margin:24px}"
           "table{border-collapse:collapse}th,td{border:1px solid #ccc;padding:4px 8px}"
           "th{background:#3d6fb6;color:#fff;text-align:left}tr:nth-child(even){background:#f4f6f9}"
           "td.null{color:#999;font-style:italic}td.num{text-align:right}</style>")
    yield "</head><body>"
    if title:
        yield f"<h2>{esc(title)}</h2>"
    yield "<table>"
    yield "<thead><tr>" + "".join(f"<th>{esc(c)}</th>" for c in columns) + "</tr></thead>"
    yield "<tbody>"
    count = 0
    for row in rows:
        cells = []
        for value in row:
            if value is None:
                cells.append(f'<td class="null">{esc(null_text)}</td>')
            elif isinstance(value, (int, float)) and not isinstance(value, bool):
                cells.append(f'<td class="num">{esc(str(value))}</td>')
            else:
                cells.append(f"<td>{esc(text_value(value))}</td>")
        yield "<tr>" + "".join(cells) + "</tr>"
        count += 1
    yield "</tbody></table>"
    yield f"<p style=\"color:#777\">{count} rows</p>"
    yield "</body></html>"


def insert_statements(table: str, columns: Sequence[str], rows: Iterable[Sequence[Any]]) -> str:
    """``INSERT INTO`` statements (one per row) for the given values."""
    target = quote_identifier(table)
    names = ", ".join(quote_identifier(c) for c in columns)
    return "\n".join(
        f"INSERT INTO {target} ({names}) VALUES ({', '.join(sql_literal(v) for v in row)});"
        for row in rows
    )


def to_markdown(columns: Sequence[str], rows: Iterable[Sequence[Any]]) -> str:
    """Markdown table as one string (for the clipboard)."""
    return "\n".join(markdown_lines(columns, rows))


# ---------------------------------------------------------------------- files
def write_format(path: str | Path, fmt: str, columns: Sequence[str],
                 rows: Iterable[Sequence[Any]], title: str = "") -> int:
    """Write rows as JSON / Markdown / HTML; returns the number of rows written."""
    counted = 0

    def counting() -> Iterator[Sequence[Any]]:
        nonlocal counted
        for row in rows:
            counted += 1
            yield row

    with replace_when_done(path) as partial, \
            partial.open("w", encoding="utf-8", newline="\n") as handle:
        if fmt == FORMAT_JSON:
            for chunk in json_chunks(columns, counting()):
                handle.write(chunk)
        elif fmt == FORMAT_MARKDOWN:
            for line in markdown_lines(columns, counting()):
                handle.write(line + "\n")
        elif fmt == FORMAT_HTML:
            for line in html_lines(columns, counting(), title):
                handle.write(line + "\n")
        else:
            raise ValueError(f"unknown format: {fmt}")
    return counted


def export_table(db: DatabaseManager, table: str, path: str | Path, fmt: str,
                 progress: ProgressCallback | None = None) -> int:
    """Export a whole table or view (streamed in batches)."""
    columns = schema.get_column_names(db, table)
    total = schema.row_count(db, table) if progress else 0
    rows = track(db.iter_rows(f"SELECT * FROM {quote_identifier(table)}"), total, progress)
    return write_format(path, fmt, columns, rows, title=table)


# ---------------------------------------------------------------------- JSON import
def read_json_records(path: str | Path) -> tuple[list[str], list[list[Any]]]:
    """Read an array of objects (or ``{"name": [objects]}``) as columns and rows."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        raise JsonImportError(str(exc)) from exc
    if isinstance(data, dict):
        data = next((v for v in data.values() if isinstance(v, list)), [data])
    if not isinstance(data, list) or not all(isinstance(r, dict) for r in data) or not data:
        raise JsonImportError("expected a non-empty array of objects")
    columns: list[str] = []
    for record in data:
        for key in record:
            if str(key) not in columns:
                columns.append(str(key))

    def convert(value: Any) -> Any:
        if isinstance(value, bool):
            return int(value)
        if isinstance(value, (dict, list)):
            return json.dumps(value, ensure_ascii=False)
        return value

    rows = [[convert(record.get(c)) for c in columns] for record in data]
    return columns, rows


def infer_json_types(rows: Sequence[Sequence[Any]], width: int) -> list[str]:
    """INTEGER / REAL / TEXT per column from Python values."""
    kinds: list[str] = []
    for i in range(width):
        values = [r[i] for r in rows if r[i] is not None]
        if values and all(isinstance(v, int) for v in values):
            kinds.append("INTEGER")
        elif values and all(isinstance(v, (int, float)) for v in values):
            kinds.append("REAL")
        else:
            kinds.append("TEXT")
    return kinds


def import_json(db: DatabaseManager, path: str | Path, table: str,
                progress: ProgressCallback | None = None) -> int:
    """Import JSON records into ``table`` (created if missing); returns inserted rows.

    For an existing table only the keys that match its columns are inserted.
    """
    columns, rows = read_json_records(path)
    with db.savepoint():
        existing = schema.get_writable_columns(db, table) if table in schema.list_tables(db) \
            else None
        if existing is None:
            types = infer_json_types(rows, len(columns))
            defs = ", ".join(f"{quote_identifier(c)} {t}"
                             for c, t in zip(columns, types, strict=True))
            db.execute(f"CREATE TABLE {quote_identifier(table)} ({defs})")
            keep = list(range(len(columns)))
        else:
            lowered = {c.lower() for c in existing}
            keep, used = [], set()
            for i, column in enumerate(columns):  # first key wins for "name" vs "NAME"
                if column.lower() in lowered and column.lower() not in used:
                    keep.append(i)
                    used.add(column.lower())
            if not keep:
                raise JsonImportError("no JSON key matches a column of the table")
        names = ", ".join(quote_identifier(columns[i]) for i in keep)
        marks = ", ".join("?" for _ in keep)
        return db.executemany(
            f"INSERT INTO {quote_identifier(table)} ({names}) VALUES ({marks})",
            ([row[i] for i in keep] for row in track(rows, len(rows), progress)),
        )
