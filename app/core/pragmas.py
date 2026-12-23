"""Reading and writing the PRAGMAs shown in the Edit Pragmas tab."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.core.database import DatabaseManager


@dataclass(frozen=True)
class PragmaDef:
    """Metadata describing how a pragma is edited."""

    name: str
    kind: str  # 'bool', 'enum', 'int', 'readonly'
    options: tuple[str, ...] = field(default_factory=tuple)  # for 'enum'
    needs_no_transaction: bool = False


PRAGMAS: tuple[PragmaDef, ...] = (
    PragmaDef("foreign_keys", "bool", needs_no_transaction=True),
    PragmaDef("journal_mode", "enum",
              ("DELETE", "TRUNCATE", "PERSIST", "MEMORY", "WAL", "OFF"),
              needs_no_transaction=True),
    PragmaDef("synchronous", "enum", ("OFF", "NORMAL", "FULL", "EXTRA")),
    PragmaDef("user_version", "int"),
    PragmaDef("cache_size", "int"),
    PragmaDef("auto_vacuum", "enum", ("NONE", "FULL", "INCREMENTAL")),
    PragmaDef("encoding", "readonly"),
    PragmaDef("page_size", "readonly"),
)
PRAGMA_BY_NAME = {p.name: p for p in PRAGMAS}

# SQLite returns numbers for these enum pragmas.
_ENUM_FROM_INT = {
    "synchronous": ("OFF", "NORMAL", "FULL", "EXTRA"),
    "auto_vacuum": ("NONE", "FULL", "INCREMENTAL"),
}


def get_pragma(db: DatabaseManager, name: str) -> Any:
    """Read one pragma value (enums normalised to upper-case names, bools to bool)."""
    definition = PRAGMA_BY_NAME.get(name)
    if definition is None:
        raise ValueError(f"Unsupported pragma: {name}")
    row = db.fetchone(f"PRAGMA {name}")
    value = row[0] if row else None
    if definition.kind == "bool":
        return bool(value)
    if definition.kind == "enum":
        if name in _ENUM_FROM_INT and isinstance(value, int):
            options = _ENUM_FROM_INT[name]
            return options[value] if 0 <= value < len(options) else str(value)
        return str(value).upper()
    return value


def get_pragmas(db: DatabaseManager) -> dict[str, Any]:
    """Read every supported pragma."""
    return {p.name: get_pragma(db, p.name) for p in PRAGMAS}


def format_pragma_value(name: str, value: Any) -> str:
    """Validate a value and render it for a PRAGMA statement (pragmas take no parameters)."""
    definition = PRAGMA_BY_NAME.get(name)
    if definition is None:
        raise ValueError(f"Unsupported pragma: {name}")
    if definition.kind == "readonly":
        raise ValueError(f"Pragma {name} is read-only")
    if definition.kind == "bool":
        return "1" if value in (True, 1, "1", "ON", "on", "true", "True") else "0"
    if definition.kind == "int":
        return str(int(value))
    text = str(value).upper()
    if text not in definition.options:
        raise ValueError(f"Invalid value {value!r} for pragma {name}")
    return text


def set_pragma(db: DatabaseManager, name: str, value: Any) -> None:
    """Change a pragma.

    foreign_keys and journal_mode have no effect inside a transaction, so a
    RuntimeError is raised if changes are pending (the UI asks to write them first).
    auto_vacuum only takes effect after VACUUM on an existing database.
    """
    rendered = format_pragma_value(name, value)
    if PRAGMA_BY_NAME[name].needs_no_transaction and db.in_transaction:
        raise RuntimeError(f"PRAGMA {name} cannot be changed while changes are pending")
    db.execute(f"PRAGMA {name} = {rendered}")
