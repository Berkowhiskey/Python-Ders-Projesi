"""SQL auto-completion: keywords, functions, table and column names (no Qt).

The UI passes the text before the cursor, the whole statement and the schema;
this module decides what the user is typing and which names fit.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field

from app.core.utils import quote_identifier

SQL_KEYWORDS = (
    "ABORT ACTION ADD AFTER ALL ALTER ALWAYS ANALYZE AND AS ASC ATTACH AUTOINCREMENT BEFORE "
    "BEGIN BETWEEN BY CASCADE CASE CAST CHECK COLLATE COLUMN COMMIT CONFLICT CONSTRAINT CREATE "
    "CROSS CURRENT CURRENT_DATE CURRENT_TIME CURRENT_TIMESTAMP DATABASE DEFAULT DEFERRABLE "
    "DEFERRED DELETE DESC DETACH DISTINCT DO DROP EACH ELSE END ESCAPE EXCEPT EXCLUDE EXCLUSIVE "
    "EXISTS EXPLAIN FAIL FILTER FIRST FOLLOWING FOR FOREIGN FROM FULL GENERATED GLOB GROUP "
    "GROUPS HAVING IF IGNORE IMMEDIATE IN INDEX INDEXED INITIALLY INNER INSERT INSTEAD "
    "INTERSECT INTO IS ISNULL JOIN KEY LAST LEFT LIKE LIMIT MATCH MATERIALIZED NATURAL NO NOT "
    "NOTHING NOTNULL NULL NULLS OF OFFSET ON OR ORDER OTHERS OUTER OVER PARTITION PLAN PRAGMA "
    "PRECEDING PRIMARY QUERY RAISE RANGE RECURSIVE REFERENCES REGEXP REINDEX RELEASE RENAME "
    "REPLACE RESTRICT RETURNING RIGHT ROLLBACK ROW ROWID ROWS SAVEPOINT SELECT SET STRICT TABLE "
    "TEMP TEMPORARY THEN TIES TO TRANSACTION TRIGGER UNBOUNDED UNION UNIQUE UPDATE USING VACUUM "
    "VALUES VIEW VIRTUAL WHEN WHERE WINDOW WITH WITHOUT"
).split()
SQL_TYPES = "INTEGER INT TEXT REAL BLOB NUMERIC VARCHAR CHAR BOOLEAN DATE DATETIME FLOAT DOUBLE"
SQL_FUNCTIONS = (
    "abs avg changes char coalesce count date datetime glob group_concat hex ifnull iif instr "
    "julianday last_insert_rowid length lower ltrim max min nullif printf quote random "
    "randomblob replace round rtrim sqlite_version strftime substr substring sum time "
    "total total_changes trim typeof unicode upper zeroblob json json_extract json_object "
    "json_array row_number rank dense_rank lag lead first_value last_value"
).split()

KIND_COLUMN, KIND_TABLE, KIND_VIEW, KIND_KEYWORD, KIND_FUNCTION = (
    "column", "table", "view", "keyword", "function")
_KEYWORD_SET = {k.upper() for k in SQL_KEYWORDS}
_IDENT = r'"(?:[^"]|"")+"|\[[^\]]+\]|`[^`]+`|[^\W\d][\w$]*'
_TABLE_REF = re.compile(
    rf"(?:\bFROM|\bJOIN|\bUPDATE|\bINTO|,)\s+({_IDENT})(?:\s+(?:AS\s+)?({_IDENT}))?",
    re.IGNORECASE,
)
_WORD_AT_END = re.compile(rf"(?:({_IDENT})\s*\.\s*)?([\w$]*)$")


@dataclass(frozen=True)
class CompletionItem:
    """One suggestion: ``text`` is shown, ``insert`` replaces the typed prefix."""

    text: str
    insert: str
    kind: str


@dataclass
class Completion:
    """The typed prefix and the matching suggestions."""

    prefix: str
    items: list[CompletionItem] = field(default_factory=list)
    qualifier: str | None = None


def unquote(name: str) -> str:
    """Remove SQL identifier quotes ("x", [x], `x`)."""
    if len(name) >= 2 and name[0] == name[-1] == '"':
        return name[1:-1].replace('""', '"')
    if len(name) >= 2 and (name[0], name[-1]) in (("[", "]"), ("`", "`")):
        return name[1:-1]
    return name


def needs_quoting(name: str) -> bool:
    """True if ``name`` cannot be written as a bare identifier."""
    return not re.fullmatch(r"[^\W\d][\w$]*", name) or name.upper() in _KEYWORD_SET


def identifier_text(name: str) -> str:
    """Identifier as it should be inserted into SQL (quoted only when necessary)."""
    return quote_identifier(name) if needs_quoting(name) else name


def extract_aliases(sql: str, tables: Iterable[str]) -> dict[str, str]:
    """Map of lower-case alias (and table name) to the real table name.

    Only names of known tables are accepted, so commas in select lists and other
    noise are ignored.
    """
    by_lower = {t.lower(): t for t in tables}
    aliases: dict[str, str] = {}
    for match in _TABLE_REF.finditer(sql):
        table = by_lower.get(unquote(match.group(1)).lower())
        if table is None:
            continue
        aliases[table.lower()] = table
        alias = match.group(2)
        if alias and unquote(alias).upper() not in _KEYWORD_SET:
            aliases[unquote(alias).lower()] = table
    return aliases


def _starts(name: str, prefix: str) -> bool:
    return name.casefold().startswith(prefix.casefold())


def get_completions(
    text_before_cursor: str,
    statement: str,
    columns: dict[str, list[str]],
    views: Iterable[str] = (),
    min_prefix: int = 1,
) -> Completion:
    """Suggestions for the word that ends at the cursor.

    ``columns`` maps every table/view name to its column names. After ``x.``
    only the columns of table/alias ``x`` are offered. Otherwise columns of the
    tables used in ``statement`` come first, then table names, keywords,
    functions and the remaining columns.
    """
    match = _WORD_AT_END.search(text_before_cursor)
    qualifier = match.group(1) if match else None
    prefix = match.group(2) if match else ""
    view_set = {v.lower() for v in views}
    aliases = extract_aliases(statement, columns)

    if qualifier is not None:
        name = unquote(qualifier).lower()
        table = aliases.get(name) or next((t for t in columns if t.lower() == name), None)
        items = [CompletionItem(c, identifier_text(c), KIND_COLUMN)
                 for c in columns.get(table, []) if _starts(c, prefix)] if table else []
        return Completion(prefix, items, qualifier)

    if len(prefix) < min_prefix:
        return Completion(prefix)
    used = list(dict.fromkeys(aliases.values()))
    items: list[CompletionItem] = []
    seen: set[tuple[str, str]] = set()

    def add(text: str, insert: str, kind: str) -> None:
        key = (text.lower(), kind)
        if key not in seen and _starts(text, prefix):
            seen.add(key)
            items.append(CompletionItem(text, insert, kind))

    for table in used:
        for col in columns.get(table, []):
            add(col, identifier_text(col), KIND_COLUMN)
    for table in columns:
        add(table, identifier_text(table), KIND_VIEW if table.lower() in view_set else KIND_TABLE)
    lower = prefix.islower()
    for word in SQL_KEYWORDS:
        add(word, word.lower() if lower else word, KIND_KEYWORD)
    for word in SQL_FUNCTIONS:
        add(word, (word if lower else word.upper()) + "(", KIND_FUNCTION)
    for table in columns:
        if table not in used:
            for col in columns[table]:
                add(col, identifier_text(col), KIND_COLUMN)
    if len(items) == 1 and items[0].text.casefold() == prefix.casefold():
        items = []  # the word is already complete
    return Completion(prefix, items)
