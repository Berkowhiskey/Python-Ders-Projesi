"""Generic SQL helpers: identifier quoting, statement splitting, literals."""

from __future__ import annotations

import os
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# Characters that may start a token we have to skip over while scanning SQL.
_SPECIAL = re.compile(r"""['"`\[;]|--|/\*""")
_WORD = re.compile(r"[A-Za-z_]+")

WRITE_KEYWORDS = frozenset(
    {"INSERT", "UPDATE", "DELETE", "REPLACE", "CREATE", "ALTER", "DROP", "REINDEX", "ANALYZE"}
)
DDL_KEYWORDS = frozenset({"CREATE", "ALTER", "DROP"})
TRANSACTION_KEYWORDS = frozenset({"BEGIN", "COMMIT", "END", "ROLLBACK", "SAVEPOINT", "RELEASE"})
# Pragmas that are a no-op (or an error) inside a transaction.
NO_TRANSACTION_PRAGMAS = frozenset({"foreign_keys", "journal_mode"})


def quote_identifier(name: str) -> str:
    """Quote an SQL identifier (table/column name) with double quotes."""
    return '"' + str(name).replace('"', '""') + '"'


def sql_literal(value: Any) -> str:
    """Render a Python value as an SQL literal (used only for generated SQL text files)."""
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if value != value:  # NaN
            return "NULL"
        if value in (float("inf"), float("-inf")):
            return "9e999" if value > 0 else "-9e999"
        return repr(value)
    if isinstance(value, (bytes, bytearray, memoryview)):
        return "X'" + bytes(value).hex().upper() + "'"
    return "'" + str(value).replace("'", "''") + "'"


@dataclass(frozen=True)
class SqlStatement:
    """One statement extracted from an SQL script."""

    sql: str
    start: int  # offset of the first meaningful character in the original text
    end: int  # offset just after the statement (after ';' if present)
    line: int  # 1-based line number of ``start``


def _skip_token(text: str, pos: int, token: str) -> int:
    """Return the position just after a string/identifier/comment starting at ``pos``."""
    if token == "--":
        nl = text.find("\n", pos)
        return len(text) if nl == -1 else nl + 1
    if token == "/*":
        close = text.find("*/", pos + 2)
        return len(text) if close == -1 else close + 2
    closing = "]" if token == "[" else token
    close = text.find(closing, pos + 1)
    # A doubled quote ('') simply closes and reopens the literal, so a plain search works.
    return len(text) if close == -1 else close + 1


def _meaningful_start(text: str, start: int, end: int) -> int:
    """Skip whitespace and comments; return the first meaningful offset or ``end``."""
    pos = start
    while pos < end:
        ch = text[pos]
        if ch.isspace():
            pos += 1
        elif text.startswith("--", pos):
            pos = _skip_token(text, pos, "--")
        elif text.startswith("/*", pos):
            pos = _skip_token(text, pos, "/*")
        else:
            return pos
    return end


def split_sql_statements(text: str) -> list[SqlStatement]:
    """Split an SQL script into single statements.

    Semicolons inside string literals, quoted identifiers and comments are ignored.
    ``sqlite3.complete_statement`` decides whether a semicolon really ends a statement,
    so ``CREATE TRIGGER ... BEGIN ...; END;`` stays in one piece. Comment-only chunks
    are dropped.
    """
    statements: list[SqlStatement] = []
    stmt_start = 0
    pos = 0
    length = len(text)
    line, line_pos = 1, 0  # counted onwards from the last statement, not from the start

    def emit(end: int) -> None:
        nonlocal line, line_pos
        begin = _meaningful_start(text, stmt_start, end)
        if begin >= end:
            return
        sql = text[begin:end].rstrip()
        if not sql or sql == ";":
            return
        line += text.count("\n", line_pos, begin)
        line_pos = begin
        statements.append(SqlStatement(sql, begin, end, line))

    while pos < length:
        match = _SPECIAL.search(text, pos)
        if match is None:
            break
        token = match.group()
        if token == ";":
            pos = match.end()
            if sqlite3.complete_statement(text[stmt_start:pos]):
                emit(pos)
                stmt_start = pos
        else:
            pos = _skip_token(text, match.start(), token)
    emit(length)
    return statements


def strip_comments(sql: str) -> str:
    """Remove SQL comments (outside of string literals)."""
    out: list[str] = []
    pos = 0
    while True:
        match = _SPECIAL.search(sql, pos)
        if match is None:
            out.append(sql[pos:])
            break
        token = match.group()
        out.append(sql[pos : match.start()])
        if token == ";":
            out.append(";")
            pos = match.end()
            continue
        end = _skip_token(sql, match.start(), token)
        if token in ("--", "/*"):
            out.append(" ")
        else:
            out.append(sql[match.start() : end])
        pos = end
    return "".join(out)


def _strip_literals(sql: str) -> str:
    """Remove comments and string/identifier literals, keeping only bare SQL words."""
    out: list[str] = []
    pos = 0
    while True:
        match = _SPECIAL.search(sql, pos)
        if match is None:
            out.append(sql[pos:])
            break
        out.append(sql[pos : match.start()])
        out.append(" ")
        pos = match.end() if match.group() == ";" else _skip_token(sql, match.start(), match.group())
    return "".join(out)


def statement_keyword(sql: str) -> str:
    """Return the first SQL keyword of a statement in upper case ('' if none)."""
    match = _WORD.search(strip_comments(sql))
    return match.group().upper() if match else ""


def is_write_statement(sql: str) -> bool:
    """Heuristic: does this statement modify the database (and thus need a transaction)?"""
    keyword = statement_keyword(sql)
    if keyword in WRITE_KEYWORDS:
        return True
    if keyword == "WITH":
        words = {w.upper() for w in _WORD.findall(_strip_literals(sql))}
        return bool(words & {"INSERT", "UPDATE", "DELETE", "REPLACE"})
    return False


def is_ddl_statement(sql: str) -> bool:
    """True for CREATE / ALTER / DROP statements."""
    return statement_keyword(sql) in DDL_KEYWORDS


def is_transaction_statement(sql: str) -> bool:
    """True for BEGIN / COMMIT / END / ROLLBACK / SAVEPOINT / RELEASE."""
    return statement_keyword(sql) in TRANSACTION_KEYWORDS


def needs_no_transaction(sql: str) -> bool:
    """True if the statement cannot run (or has no effect) inside a transaction.

    Covers VACUUM, ATTACH/DETACH and ``PRAGMA foreign_keys/journal_mode = ...``.
    """
    keyword = statement_keyword(sql)
    if keyword in {"VACUUM", "ATTACH", "DETACH"}:
        return True
    if keyword == "PRAGMA":
        bare = _strip_literals(sql)
        match = re.search(r"PRAGMA\s+(?:\w+\s*\.\s*)?(\w+)\s*(=|\()", bare, re.IGNORECASE)
        return bool(match) and match.group(1).lower() in NO_TRANSACTION_PRAGMAS
    return False


def fold_text(text: str) -> str:
    """Case-fold for searching; Turkish dotted/dotless i are treated as equal."""
    return text.replace("İ", "i").replace("I", "i").replace("ı", "i").casefold()


# "ç" sorts after every "c…" and before "d": base letter + the highest character.
_AFTER = "\uffff"
_TR_SORT = str.maketrans({
    "I": "h" + _AFTER, "ı": "h" + _AFTER, "İ": "i",
    **{ch: base + _AFTER for base, letters in
       {"c": "çÇ", "g": "ğĞ", "o": "öÖ", "s": "şŞ", "u": "üÜ"}.items() for ch in letters},
    "â": "a", "Â": "a", "î": "i", "Î": "i", "û": "u", "Û": "u",
})


def turkish_sort_key(text: str) -> str:
    """Key that orders text by the Turkish alphabet, ignoring case (c < ç < d, h < ı < i)."""
    return text.translate(_TR_SORT).lower()


def app_data_dir() -> Path:
    """Folder for the log file and query history (``PYDB_DATA_DIR`` overrides it)."""
    custom = os.environ.get("PYDB_DATA_DIR")
    return Path(custom) if custom else Path.home() / ".pydbbrowser"


def human_size(num_bytes: int) -> str:
    """Format a byte count like '12.3 KB'."""
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{int(size)} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} GB"
