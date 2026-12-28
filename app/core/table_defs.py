"""Table/index definitions and a best-effort CREATE TABLE parser (no database access)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.core.utils import strip_comments

_BARE_TOKEN = re.compile(r"[^\s(),'\"`\[]+")
_COLUMN_CONSTRAINT_WORDS = {
    "CONSTRAINT", "PRIMARY", "NOT", "NULL", "UNIQUE", "CHECK", "DEFAULT", "COLLATE",
    "REFERENCES", "GENERATED", "AS",
}
_FK_WORDS = {
    "ON", "DELETE", "UPDATE", "SET", "NULL", "DEFAULT", "CASCADE", "RESTRICT", "NO", "ACTION",
    "MATCH", "DEFERRABLE", "INITIALLY", "DEFERRED", "IMMEDIATE", "NOT",
}
_TABLE_CONSTRAINT_WORDS = {"CONSTRAINT", "PRIMARY", "UNIQUE", "CHECK", "FOREIGN"}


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
    generated: str | None = None  # raw "GENERATED ALWAYS AS (...) STORED" clause
    original_name: str | None = None  # name in the existing table (Modify Table)

    def definition_key(self) -> tuple:
        """Everything except the names, to detect definition changes."""
        return (self.type.strip().upper(), self.not_null, self.primary_key, self.autoincrement,
                self.unique, (self.default or None), (self.check or None),
                (self.collate or None), self.fk_table or None, self.fk_column or None,
                self.fk_actions or None, self.generated or None)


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
        elif word in ("GENERATED", "AS"):
            end = i
            while end < len(tokens) and not tokens[end].startswith("("):
                end += 1
            end += 1
            if end < len(tokens) and tokens[end].upper() in ("STORED", "VIRTUAL"):
                end += 1
            col.generated = " ".join(tokens[i:end])
            i = end
        else:  # ON CONFLICT clauses, unknown: skip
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
