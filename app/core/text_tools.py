"""Editor helpers without Qt: find/replace, comment toggling and a simple SQL formatter."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.core.completion import SQL_FUNCTIONS, SQL_KEYWORDS, SQL_TYPES

# ---------------------------------------------------------------------- find / replace


def _pattern(needle: str, case_sensitive: bool, whole_word: bool) -> re.Pattern[str]:
    body = re.escape(needle)
    if whole_word:
        body = rf"(?<![\w$]){body}(?![\w$])"
    return re.compile(body, 0 if case_sensitive else re.IGNORECASE)


def find_all(text: str, needle: str, case_sensitive: bool = False,
             whole_word: bool = False) -> list[tuple[int, int]]:
    """``(start, end)`` of every match of ``needle`` in ``text``."""
    if not needle:
        return []
    return [m.span() for m in _pattern(needle, case_sensitive, whole_word).finditer(text)]


def replace_all(text: str, needle: str, replacement: str, case_sensitive: bool = False,
                whole_word: bool = False) -> tuple[str, int]:
    """Replace every match; returns the new text and the number of replacements."""
    if not needle:
        return text, 0
    return _pattern(needle, case_sensitive, whole_word).subn(lambda _m: replacement, text)


# ---------------------------------------------------------------------- comments


def toggle_comment(lines: list[str]) -> list[str]:
    """Comment lines out with ``-- `` or, if all are commented, uncomment them."""
    content = [line for line in lines if line.strip()]
    if not content:
        return list(lines)
    if all(line.lstrip().startswith("--") for line in content):
        result = []
        for line in lines:
            stripped = line.lstrip()
            if stripped.startswith("--"):
                indent = line[: len(line) - len(stripped)]
                rest = stripped[2:]
                result.append(indent + (rest[1:] if rest.startswith(" ") else rest))
            else:
                result.append(line)
        return result
    indent = min(len(line) - len(line.lstrip()) for line in content)
    return [line[:indent] + "-- " + line[indent:] if line.strip() else line for line in lines]


# ---------------------------------------------------------------------- formatter

_TOKEN = re.compile(
    r"""(?P<ws>\s+)
      | (?P<line_comment>--[^\n]*)
      | (?P<block_comment>/\*.*?(?:\*/|$))
      | (?P<string>'(?:[^']|'')*'?)
      | (?P<ident>"(?:[^"]|"")*"?|\[[^\]]*\]?|`[^`]*`?)
      | (?P<number>\d+(?:\.\d*)?(?:[eE][+-]?\d+)?|\.\d+)
      | (?P<word>[^\W\d][\w$]*|[?:@$][\w$]*)
      | (?P<op><>|<=|>=|!=|==|\|\||<<|>>|[-+*/%=<>&|~])
      | (?P<punct>[(),.;])
      | (?P<other>.)""",
    re.VERBOSE | re.DOTALL,
)
_KEYWORDS = {k.upper() for k in SQL_KEYWORDS} | set(SQL_TYPES.split())
_FUNCTIONS = {f.upper() for f in SQL_FUNCTIONS}
_CLAUSES = (
    ("GROUP", "BY"), ("ORDER", "BY"), ("PARTITION", "BY"), ("UNION", "ALL"), ("INSERT", "INTO"),
    ("DELETE", "FROM"), ("LEFT", "OUTER", "JOIN"), ("LEFT", "JOIN"), ("INNER", "JOIN"),
    ("CROSS", "JOIN"), ("NATURAL", "JOIN"), ("FULL", "OUTER", "JOIN"), ("RIGHT", "JOIN"),
    ("SELECT",), ("FROM",), ("WHERE",), ("HAVING",), ("LIMIT",), ("UNION",), ("EXCEPT",),
    ("INTERSECT",), ("VALUES",), ("UPDATE",), ("SET",), ("JOIN",), ("RETURNING",),
    ("REPLACE", "INTO"), ("WINDOW",),
)
_INDENT = "    "


@dataclass
class _Token:
    kind: str
    text: str
    space_before: bool  # there was whitespace before it in the original text


def _tokens(sql: str) -> list[_Token]:
    tokens: list[_Token] = []
    space = False
    for match in _TOKEN.finditer(sql):
        kind = match.lastgroup or "other"
        if kind == "ws":
            space = True
            continue
        text = match.group()
        if kind == "word" and text.upper() in _KEYWORDS:
            kind = "keyword"
        tokens.append(_Token(kind, text, space))
        space = False
    return tokens


def _clause_at(tokens: list[_Token], i: int) -> int:
    """Length of the clause keyword sequence starting at ``tokens[i]`` (0 if none)."""
    for words in _CLAUSES:
        part = tokens[i:i + len(words)]
        if len(part) == len(words) and all(
                t.kind == "keyword" and t.text.upper() == w for t, w in zip(part, words,
                                                                              strict=True)):
            return len(words)
    return 0


def format_sql(sql: str) -> str:
    """Re-indent SQL: upper-case keywords, one clause per line, one select item per line.

    Strings, quoted identifiers and comments are kept verbatim. Sub-queries in
    parentheses stay on one line; the column list of CREATE TABLE is broken up.
    """
    tokens = _tokens(sql)
    out: list[str] = []
    line: list[str] = []
    depth = 0
    clause = ""
    breaking_parens: list[int] = []  # depths whose content is broken one item per line
    statement_start = True

    def flush() -> None:
        text = "".join(line).rstrip()
        if text:
            out.append(text)
        line.clear()

    def newline(indent: str = "") -> None:
        flush()
        line.append(indent)

    def add(text: str, space: bool) -> None:
        if space and line and line[-1] and not line[-1].endswith((" ", "(", ".")):
            line.append(" ")
        line.append(text)

    i = 0
    while i < len(tokens):
        tok = tokens[i]
        upper = tok.text.upper()
        prev = tokens[i - 1] if i else None
        nxt = tokens[i + 1] if i + 1 < len(tokens) else None

        if tok.kind in ("line_comment", "block_comment"):
            add(tok.text, True)
            if tok.kind == "line_comment":
                newline(_INDENT if depth else "")
            i += 1
            continue

        if tok.kind == "keyword" and depth == 0:
            size = _clause_at(tokens, i)
            if size:
                words = " ".join(t.text.upper() for t in tokens[i:i + size])
                if not statement_start:
                    newline()
                add(words, True)
                clause = words.split()[-1] if words != "UNION ALL" else "UNION"
                if words in ("UNION", "UNION ALL", "EXCEPT", "INTERSECT"):
                    newline()
                statement_start = False
                i += size
                continue
            if upper in ("AND", "OR") and clause in ("WHERE", "HAVING", "JOIN"):
                newline(_INDENT)
                add(upper, False)
                i += 1
                continue
            if upper == "ON" and clause == "JOIN":
                add("ON", True)
                i += 1
                continue

        statement_start = False
        if tok.kind == "keyword":
            is_call = nxt is not None and nxt.text == "(" and upper in _FUNCTIONS
            add(tok.text if is_call else upper, True)
        elif tok.kind == "punct":
            if tok.text == "(":
                function_call = prev is not None and (
                    (prev.kind in ("word", "ident") or
                     (prev.kind == "keyword" and prev.text.upper() in _FUNCTIONS))
                    and not tok.space_before)
                add("(", not function_call)
                depth += 1
                is_create = (depth == 1 and len(out) == 0 and
                             re.match(r"\s*CREATE\s+(?:TEMP\w*\s+)?TABLE\b",
                                      "".join(line), re.IGNORECASE) is not None)
                if is_create:
                    breaking_parens.append(depth)
                    newline(_INDENT)
            elif tok.text == ")":
                if breaking_parens and breaking_parens[-1] == depth:
                    breaking_parens.pop()
                    newline()
                    line.append(")")
                else:
                    line.append(")")
                depth = max(0, depth - 1)
            elif tok.text == ",":
                line.append(",")
                if breaking_parens and depth == breaking_parens[-1]:
                    newline(_INDENT)
                elif depth == 0 and clause == "SELECT":
                    newline(_INDENT)
            elif tok.text == ".":
                line.append(".")
            elif tok.text == ";":
                line.append(";")
                flush()
                out.append("")
                depth, clause, breaking_parens, statement_start = 0, "", [], True
        elif tok.kind == "op":
            add(tok.text, tok.space_before)
            if nxt is not None and not nxt.space_before:
                line.append("")  # keep "a=b" / "-1" exactly as written
        else:
            add(tok.text, True)
        i += 1
    flush()
    while out and out[-1] == "":
        out.pop()
    return "\n".join(out)
