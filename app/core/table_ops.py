"""DDL generation and execution: CREATE/ALTER/DROP TABLE, CREATE/DROP INDEX."""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass, field, replace

from app.core import schema
from app.core.database import DatabaseManager
from app.core.utils import quote_identifier, sql_literal, strip_comments

COMMON_TYPES = ["INTEGER", "TEXT", "REAL", "NUMERIC", "BLOB"]
DROPPABLE_TYPES = ("table", "view", "index", "trigger")

_NUMBER = re.compile(r"[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?")
_TYPE = re.compile(r"[A-Za-z_][\w ]*(\(\s*[+-]?\d+\s*(,\s*[+-]?\d+\s*)?\))?")
_BARE_TOKEN = re.compile(r"[^\s(),'\"`\[]+")
_DEFAULT_KEYWORDS = {"NULL", "CURRENT_TIME", "CURRENT_DATE", "CURRENT_TIMESTAMP", "TRUE", "FALSE"}
_COLUMN_CONSTRAINT_WORDS = {
    "CONSTRAINT", "PRIMARY", "NOT", "NULL", "UNIQUE", "CHECK", "DEFAULT", "COLLATE",
    "REFERENCES", "GENERATED", "AS",
}
_FK_WORDS = {
    "ON", "DELETE", "UPDATE", "SET", "NULL", "DEFAULT", "CASCADE", "RESTRICT", "NO", "ACTION",
    "MATCH", "DEFERRABLE", "INITIALLY", "DEFERRED", "IMMEDIATE", "NOT",
}
_TABLE_CONSTRAINT_WORDS = {"CONSTRAINT", "PRIMARY", "UNIQUE", "CHECK", "FOREIGN"}


class ForeignKeysEnabledError(RuntimeError):
    """The change needs a table rebuild, which is unsafe while foreign_keys = ON."""


@dataclass
class ColumnDef:
    """Definition of one column in the Create/Modify Table dialog."""

    name: str
    type: str = ""
    not_null: bool = False
    primary_key: bool = False
    autoincrement: bool = False
    unique: bool = False
    default: str | None = None  # raw SQL expression or plain text (quoted automatically)
    check: str | None = None  # expression inside CHECK ( ... )
    collate: str | None = None
    fk_table: str | None = None
    fk_column: str | None = None
    fk_actions: str | None = None  # e.g. "ON DELETE CASCADE"
    original_name: str | None = None  # name in the existing table (Modify Table)

    def definition_key(self) -> tuple:
        """Everything except the names, to detect definition changes."""
        return (self.type.strip().upper(), self.not_null, self.primary_key, self.autoincrement,
                self.unique, (self.default or None), (self.check or None),
                (self.collate or None), self.fk_table or None, self.fk_column or None,
                self.fk_actions or None)


@dataclass
class TableDef:
    """Definition of a table."""

    name: str
    columns: list[ColumnDef] = field(default_factory=list)
    without_rowid: bool = False
    strict: bool = False
    constraints: list[str] = field(default_factory=list)  # raw table constraints


@dataclass
class IndexDef:
    """Definition of an index."""

    name: str
    table: str
    columns: list[tuple[str, str]] = field(default_factory=list)  # (column, 'ASC'|'DESC')
    unique: bool = False
    where: str | None = None


# ---------------------------------------------------------------------- SQL generation
def format_default(value: str) -> str:
    """Turn a user-entered default into SQL: numbers/keywords/expressions stay, text is quoted."""
    v = value.strip()
    if (
        _NUMBER.fullmatch(v)
        or v.upper() in _DEFAULT_KEYWORDS
        or (v.startswith("(") and v.endswith(")"))
        or (len(v) >= 2 and v[0] == v[-1] == "'")
        or re.fullmatch(r"[xX]'[0-9a-fA-F]*'", v)
    ):
        return v
    return sql_literal(v)


def build_column_sql(col: ColumnDef, inline_pk: bool = False) -> str:
    """SQL for a single column definition."""
    parts = [quote_identifier(col.name)]
    if col.type.strip():
        parts.append(col.type.strip())
    if col.not_null:
        parts.append("NOT NULL")
    if inline_pk:
        parts.append("PRIMARY KEY AUTOINCREMENT" if col.autoincrement else "PRIMARY KEY")
    if col.unique:
        parts.append("UNIQUE")
    if col.default is not None and col.default.strip() != "":
        parts.append(f"DEFAULT {format_default(col.default)}")
    if col.check and col.check.strip():
        parts.append(f"CHECK ({col.check.strip()})")
    if col.collate and col.collate.strip():
        parts.append(f"COLLATE {col.collate.strip()}")
    if col.fk_table:
        ref = f"REFERENCES {quote_identifier(col.fk_table)}"
        if col.fk_column:
            ref += f"({quote_identifier(col.fk_column)})"
        if col.fk_actions:
            ref += f" {col.fk_actions.strip()}"
        parts.append(ref)
    return " ".join(parts)


def build_create_table_sql(table: TableDef, if_not_exists: bool = False) -> str:
    """Generate the CREATE TABLE statement for ``table``."""
    pk_cols = [c for c in table.columns if c.primary_key]
    inline = len(pk_cols) == 1
    lines = [build_column_sql(c, inline_pk=inline and c.primary_key) for c in table.columns]
    if len(pk_cols) > 1:
        lines.append(
            "PRIMARY KEY (" + ", ".join(quote_identifier(c.name) for c in pk_cols) + ")"
        )
    lines.extend(c.strip() for c in table.constraints if c.strip())
    head = "CREATE TABLE IF NOT EXISTS " if if_not_exists else "CREATE TABLE "
    sql = head + quote_identifier(table.name) + " (\n    " + ",\n    ".join(lines) + "\n)"
    options = []
    if table.without_rowid:
        options.append("WITHOUT ROWID")
    if table.strict:
        options.append("STRICT")
    if options:
        sql += " " + ", ".join(options)
    return sql


def validate_table_def(table: TableDef) -> list[tuple[str, str]]:
    """Return a list of ``(error_code, detail)``; empty means the definition is valid."""
    errors: list[tuple[str, str]] = []
    if not table.name.strip():
        errors.append(("empty_table_name", ""))
    if not table.columns:
        errors.append(("no_columns", ""))
    seen: set[str] = set()
    pk_cols = [c for c in table.columns if c.primary_key]
    for col in table.columns:
        if not col.name.strip():
            errors.append(("empty_column_name", ""))
            continue
        key = col.name.lower()
        if key in seen:
            errors.append(("duplicate_column", col.name))
        seen.add(key)
        if col.type.strip() and not _TYPE.fullmatch(col.type.strip()):
            errors.append(("invalid_type", col.type))
        if col.autoincrement and (
            not col.primary_key or len(pk_cols) != 1 or col.type.strip().upper() != "INTEGER"
        ):
            errors.append(("autoincrement_requires_integer_pk", col.name))
    if table.without_rowid and not pk_cols and not any(
        c.upper().startswith(("PRIMARY", "CONSTRAINT")) for c in table.constraints
    ):
        errors.append(("without_rowid_requires_pk", ""))
    if table.without_rowid and any(c.autoincrement for c in table.columns):
        errors.append(("autoincrement_without_rowid", ""))
    return errors


def build_create_index_sql(index: IndexDef) -> str:
    """Generate the CREATE INDEX statement for ``index``."""
    cols = ", ".join(
        quote_identifier(name) + (" DESC" if order.upper() == "DESC" else "")
        for name, order in index.columns
    )
    sql = (
        ("CREATE UNIQUE INDEX " if index.unique else "CREATE INDEX ")
        + quote_identifier(index.name)
        + " ON "
        + quote_identifier(index.table)
        + f" ({cols})"
    )
    if index.where and index.where.strip():
        sql += f" WHERE {index.where.strip()}"
    return sql


def build_drop_sql(obj_type: str, name: str) -> str:
    """Generate DROP TABLE/VIEW/INDEX/TRIGGER."""
    obj_type = obj_type.lower()
    if obj_type not in DROPPABLE_TYPES:
        raise ValueError(f"Cannot drop object of type {obj_type!r}")
    return f"DROP {obj_type.upper()} {quote_identifier(name)}"


# ---------------------------------------------------------------------- execution
def create_table(db: DatabaseManager, table: TableDef) -> None:
    """Execute CREATE TABLE (inside the pending transaction)."""
    db.execute(build_create_table_sql(table))


def create_index(db: DatabaseManager, index: IndexDef) -> None:
    """Execute CREATE INDEX."""
    if not index.columns:
        raise ValueError("An index needs at least one column")
    db.execute(build_create_index_sql(index))


def drop_object(db: DatabaseManager, obj_type: str, name: str) -> None:
    """Drop a table, view, index or trigger."""
    db.execute(build_drop_sql(obj_type, name))


def rename_table(db: DatabaseManager, old: str, new: str) -> None:
    """ALTER TABLE ... RENAME TO ..."""
    db.execute(f"ALTER TABLE {quote_identifier(old)} RENAME TO {quote_identifier(new)}")


def add_column(db: DatabaseManager, table: str, column: ColumnDef) -> None:
    """ALTER TABLE ... ADD COLUMN ..."""
    db.execute(f"ALTER TABLE {quote_identifier(table)} ADD COLUMN {build_column_sql(column)}")


def rename_column(db: DatabaseManager, table: str, old: str, new: str) -> None:
    """ALTER TABLE ... RENAME COLUMN ... TO ..."""
    db.execute(
        f"ALTER TABLE {quote_identifier(table)} RENAME COLUMN "
        f"{quote_identifier(old)} TO {quote_identifier(new)}"
    )


def drop_column(db: DatabaseManager, table: str, column: str) -> None:
    """ALTER TABLE ... DROP COLUMN ... (SQLite >= 3.35)."""
    db.execute(f"ALTER TABLE {quote_identifier(table)} DROP COLUMN {quote_identifier(column)}")


# ---------------------------------------------------------------------- parsing
def _tokenize(text: str) -> list[str]:
    """Split SQL into words, quoted tokens, parenthesised groups and commas."""
    tokens: list[str] = []
    pos, n = 0, len(text)
    while pos < n:
        ch = text[pos]
        if ch.isspace():
            pos += 1
        elif ch in "'\"`[":
            closing = "]" if ch == "[" else ch
            end = pos + 1
            while True:
                end = text.find(closing, end)
                if end == -1:
                    end = n
                    break
                if closing != "]" and end + 1 < n and text[end + 1] == closing:
                    end += 2
                    continue
                break
            tokens.append(text[pos : end + 1])
            pos = end + 1
        elif ch == "(":
            depth, end = 0, pos
            while end < n:
                c = text[end]
                if c in "'\"`":
                    close = text.find(c, end + 1)
                    end = n if close == -1 else close
                elif c == "(":
                    depth += 1
                elif c == ")":
                    depth -= 1
                    if depth == 0:
                        break
                end += 1
            tokens.append(text[pos : end + 1])
            pos = end + 1
        elif ch == ",":
            tokens.append(",")
            pos += 1
        else:
            match = _BARE_TOKEN.match(text, pos)
            assert match is not None
            tokens.append(match.group())
            pos = match.end()
    return tokens


def unquote_identifier(token: str) -> str:
    """Remove SQL identifier quotes ("x", [x], `x`, 'x')."""
    if len(token) >= 2 and token[0] in "\"'`" and token[-1] == token[0]:
        return token[1:-1].replace(token[0] * 2, token[0])
    if len(token) >= 2 and token[0] == "[" and token[-1] == "]":
        return token[1:-1]
    return token


def _split_top_level(tokens: list[str]) -> list[list[str]]:
    parts: list[list[str]] = [[]]
    for tok in tokens:
        if tok == ",":
            parts.append([])
        else:
            parts[-1].append(tok)
    return [p for p in parts if p]


def _parse_column(tokens: list[str]) -> ColumnDef:
    col = ColumnDef(name=unquote_identifier(tokens[0]))
    i = 1
    type_parts: list[str] = []
    while i < len(tokens) and tokens[i].upper() not in _COLUMN_CONSTRAINT_WORDS:
        type_parts.append(tokens[i])
        i += 1
    col.type = " ".join(type_parts).replace(" (", "(")
    while i < len(tokens):
        word = tokens[i].upper()
        nxt = tokens[i + 1] if i + 1 < len(tokens) else ""
        if word == "CONSTRAINT":
            i += 2
        elif word == "PRIMARY":
            col.primary_key = True
            i += 2  # PRIMARY KEY
            while i < len(tokens) and tokens[i].upper() in {"ASC", "DESC", "AUTOINCREMENT", "ON",
                                                            "CONFLICT", "ROLLBACK", "ABORT",
                                                            "FAIL", "IGNORE", "REPLACE"}:
                if tokens[i].upper() == "AUTOINCREMENT":
                    col.autoincrement = True
                i += 1
        elif word == "NOT" and nxt.upper() == "NULL":
            col.not_null = True
            i += 2
        elif word == "NULL":
            i += 1
        elif word == "UNIQUE":
            col.unique = True
            i += 1
        elif word == "CHECK":
            col.check = nxt[1:-1].strip() if nxt.startswith("(") else nxt
            i += 2
        elif word == "DEFAULT":
            col.default = nxt
            i += 2
        elif word == "COLLATE":
            col.collate = nxt
            i += 2
        elif word == "REFERENCES":
            col.fk_table = unquote_identifier(nxt)
            i += 2
            if i < len(tokens) and tokens[i].startswith("("):
                col.fk_column = unquote_identifier(tokens[i][1:-1].strip())
                i += 1
            rest: list[str] = []
            while i < len(tokens):
                word = tokens[i].upper()
                prev = rest[-1].upper() if rest else ""
                following = tokens[i + 1].upper() if i + 1 < len(tokens) else ""
                if word in ("NULL", "DEFAULT") and prev != "SET":
                    break
                if word == "NOT" and following != "DEFERRABLE":
                    break
                if word not in _FK_WORDS and prev != "MATCH":
                    break
                rest.append(tokens[i])
                i += 1
            col.fk_actions = " ".join(rest) or None
        else:  # ON CONFLICT clauses, GENERATED ..., unknown: skip
            i += 1
    return col


def parse_create_table(sql: str) -> TableDef:
    """Parse a CREATE TABLE statement into a :class:`TableDef` (best effort)."""
    clean = strip_comments(sql).strip()
    tokens = _tokenize(clean)
    idx = next(i for i, t in enumerate(tokens) if t.upper() == "TABLE") + 1
    if [t.upper() for t in tokens[idx : idx + 3]] == ["IF", "NOT", "EXISTS"]:
        idx += 3
    name_token = tokens[idx]
    if idx + 1 < len(tokens) and tokens[idx + 1].startswith(".") and len(tokens[idx + 1]) > 1:
        name_token = tokens[idx + 1][1:]
        idx += 1
    elif "." in name_token and not name_token.startswith(("\"", "[", "`")):
        name_token = name_token.split(".", 1)[1]
    body = next(t for t in tokens[idx + 1 :] if t.startswith("("))
    tail = " ".join(tokens[tokens.index(body) + 1 :]).upper()
    table = TableDef(
        name=unquote_identifier(name_token),
        without_rowid="WITHOUT ROWID" in tail,
        strict="STRICT" in tail,
    )
    inner_start = clean.find(body) + 1
    inner = clean[inner_start : inner_start + len(body) - 2]
    for part_tokens in _split_top_level(_tokenize(inner)):
        if part_tokens[0].upper() in _TABLE_CONSTRAINT_WORDS:
            raw = _raw_part(part_tokens)
            pk = re.fullmatch(r"PRIMARY\s+KEY\s*\((.*)\)", raw, re.IGNORECASE | re.DOTALL)
            if pk:
                pk_names = [
                    unquote_identifier(part[0])
                    for part in _split_top_level(_tokenize(pk.group(1)))
                ]
                for col in table.columns:
                    if col.name in pk_names:
                        col.primary_key = True
                if "AUTOINCREMENT" in raw.upper() and len(pk_names) == 1:
                    for col in table.columns:
                        if col.name == pk_names[0]:
                            col.autoincrement = True
                continue
            table.constraints.append(raw)
        else:
            table.columns.append(_parse_column(part_tokens))
    for col in table.columns:
        col.original_name = col.name
    return table


def _raw_part(tokens: list[str]) -> str:
    """Re-join tokens of a table constraint, keeping the original spacing reasonably."""
    return re.sub(r"\s+", " ", " ".join(tokens)).replace(" (", "(").strip()


def load_table_def(db: DatabaseManager, table: str) -> TableDef:
    """Build a :class:`TableDef` for an existing table (parsed SQL, PRAGMA fallback)."""
    sql = schema.get_create_sql(db, table)
    if sql:
        try:
            parsed = parse_create_table(sql)
            if [c.name for c in parsed.columns] == schema.get_column_names(db, table):
                parsed.name = table
                return parsed
        except (StopIteration, IndexError, ValueError):
            pass
    cols = schema.get_columns(db, table)
    pk_count = sum(1 for c in cols if c.pk)
    autoinc = schema.has_autoincrement(db, table)
    defs = [
        ColumnDef(
            name=c.name, type=c.type, not_null=c.notnull, primary_key=bool(c.pk),
            autoincrement=autoinc and bool(c.pk) and pk_count == 1, default=c.default,
            original_name=c.name,
        )
        for c in cols
    ]
    for fk in schema.get_foreign_keys(db, table):
        for d in defs:
            if d.name == fk.from_column:
                d.fk_table, d.fk_column = fk.table, fk.to_column
    return TableDef(name=table, columns=defs, without_rowid=schema.is_without_rowid(db, table))


# ---------------------------------------------------------------------- modify table
def plan_simple_alter(old: TableDef, new: TableDef) -> list[str] | None:
    """ALTER statements turning ``old`` into ``new``, or None if a rebuild is needed."""
    if (old.without_rowid, old.strict, old.constraints) != (
        new.without_rowid, new.strict, new.constraints
    ):
        return None
    old_by_name = {c.name: c for c in old.columns}
    kept = [c for c in new.columns if c.original_name in old_by_name]
    added_idx = [i for i, c in enumerate(new.columns) if c.original_name not in old_by_name]
    if added_idx and added_idx != list(range(len(kept), len(new.columns))):
        return None  # new columns must be appended at the end
    kept_old_order = [c.name for c in old.columns if c.name in {k.original_name for k in kept}]
    if [c.original_name for c in kept] != kept_old_order:
        return None  # columns were reordered
    for col in kept:
        if col.definition_key() != old_by_name[col.original_name].definition_key():
            return None
    for i in added_idx:
        col = new.columns[i]
        default = (col.default or "").strip()
        if col.primary_key or col.unique or (col.not_null and not default):
            return None
        if default.startswith("(") or default.upper() in {
            "CURRENT_TIME", "CURRENT_DATE", "CURRENT_TIMESTAMP"
        }:
            return None
    table = quote_identifier(old.name)
    stmts: list[str] = []
    if new.name != old.name:
        stmts.append(f"ALTER TABLE {table} RENAME TO {quote_identifier(new.name)}")
        table = quote_identifier(new.name)
    for col in kept:
        if col.name != col.original_name:
            stmts.append(f"ALTER TABLE {table} RENAME COLUMN "
                         f"{quote_identifier(col.original_name)} TO {quote_identifier(col.name)}")
    kept_names = {c.original_name for c in kept}
    for col in old.columns:
        if col.name not in kept_names:
            stmts.append(f"ALTER TABLE {table} DROP COLUMN {quote_identifier(col.name)}")
    for i in added_idx:
        stmts.append(f"ALTER TABLE {table} ADD COLUMN {build_column_sql(new.columns[i])}")
    return stmts


def foreign_keys_enabled(db: DatabaseManager) -> bool:
    """Current value of PRAGMA foreign_keys."""
    row = db.fetchone("PRAGMA foreign_keys")
    return bool(row and row[0])


def alter_table(db: DatabaseManager, old: TableDef, new: TableDef) -> list[str]:
    """Apply a Modify Table change. Returns warnings (e.g. indexes that could not be restored).

    Simple changes use ALTER TABLE; anything else uses SQLite's documented procedure
    (create new table -> copy data -> drop old -> rename). Everything runs inside a
    savepoint of the pending transaction, so Revert Changes still undoes it.
    """
    errors = validate_table_def(new)
    if errors:
        raise ValueError("; ".join(f"{code} {detail}".strip() for code, detail in errors))
    stmts = plan_simple_alter(old, new)
    if stmts is not None:
        try:
            with db.savepoint():
                for stmt in stmts:
                    db.execute(stmt)
            return []
        except sqlite3.Error:
            pass  # fall back to a full rebuild
    if foreign_keys_enabled(db):
        raise ForeignKeysEnabledError("Table rebuild needs PRAGMA foreign_keys = OFF")
    with db.savepoint():
        return _rebuild_table(db, old, new)


def _rebuild_table(db: DatabaseManager, old: TableDef, new: TableDef) -> list[str]:
    warnings: list[str] = []
    old_names = {c.name for c in old.columns}
    # 1) Column renames via ALTER so indexes/triggers/views follow the new names.
    for col in new.columns:
        if col.original_name in old_names and col.name != col.original_name:
            rename_column(db, old.name, col.original_name, col.name)
    kept = [c for c in new.columns if c.original_name in old_names]
    dependents = db.fetchall(
        "SELECT type, name, sql FROM sqlite_master "
        "WHERE tbl_name = ? AND type IN ('index', 'trigger') AND sql IS NOT NULL",
        (old.name,),
    )
    tmp_name = f"pydb_tmp_{old.name}"
    db.execute("PRAGMA legacy_alter_table = ON")
    try:
        tmp_def = replace(new, name=tmp_name)
        db.execute(build_create_table_sql(tmp_def))
        if kept:
            cols = ", ".join(quote_identifier(c.name) for c in kept)
            db.execute(
                f"INSERT INTO {quote_identifier(tmp_name)} ({cols}) "
                f"SELECT {cols} FROM {quote_identifier(old.name)}"
            )
        db.execute(f"DROP TABLE {quote_identifier(old.name)}")
        db.execute(
            f"ALTER TABLE {quote_identifier(tmp_name)} RENAME TO {quote_identifier(old.name)}"
        )
    finally:
        db.execute("PRAGMA legacy_alter_table = OFF")
    for obj_type, name, sql in dependents:
        try:
            db.execute(sql)
        except sqlite3.Error as exc:
            warnings.append(f"{obj_type} {name}: {exc}")
    if new.name != old.name:
        rename_table(db, old.name, new.name)
    return warnings
