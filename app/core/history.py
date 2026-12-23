"""Persistent query history and favourites (JSON file)."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

from app.core.utils import app_data_dir


@dataclass
class HistoryEntry:
    """One executed query."""

    sql: str
    timestamp: str
    database: str = ""
    favorite: bool = False
    title: str = ""


def _fold(text: str) -> str:
    """Case-fold for searching; Turkish dotted/dotless i are treated as equal."""
    return text.replace("İ", "i").replace("I", "i").replace("ı", "i").casefold()


def default_history_path() -> Path:
    """Location of the history file in the application data folder."""
    return app_data_dir() / "history.json"


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


class QueryHistory:
    """A capped list of executed queries persisted as JSON."""

    def __init__(self, path: str | Path, max_entries: int = 500) -> None:
        self.path = Path(path)
        self.max_entries = max_entries
        self.entries: list[HistoryEntry] = []
        self.load()

    def load(self) -> None:
        """Load entries from disk (a missing or corrupt file gives an empty history)."""
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.entries = [HistoryEntry(**item) for item in data]
        except (OSError, ValueError, TypeError):
            self.entries = []

    def save(self) -> None:
        """Write entries to disk."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps([asdict(e) for e in self.entries], ensure_ascii=False, indent=1),
            encoding="utf-8",
        )

    def add(self, sql: str, database: str = "") -> HistoryEntry | None:
        """Record a query (consecutive duplicates are skipped)."""
        sql = sql.strip()
        if not sql:
            return None
        if self.entries and self.entries[0].sql == sql:
            self.entries[0].timestamp = _now()
            self.save()
            return self.entries[0]
        entry = HistoryEntry(sql, _now(), database)
        self.entries.insert(0, entry)
        favorites = [e for e in self.entries if e.favorite]
        others = [e for e in self.entries if not e.favorite][: self.max_entries]
        self.entries = sorted(favorites + others, key=lambda e: e.timestamp, reverse=True)
        self.save()
        return entry

    def add_favorite(self, sql: str, title: str = "", database: str = "") -> HistoryEntry | None:
        """Save a snippet directly as a favourite (not merged with history entries)."""
        sql = sql.strip()
        if not sql:
            return None
        entry = HistoryEntry(sql, _now(), database, favorite=True, title=title.strip())
        self.entries.insert(0, entry)
        self.save()
        return entry

    def remove(self, entry: HistoryEntry) -> None:
        """Delete one entry and persist."""
        self.entries = [e for e in self.entries if e is not entry]
        self.save()

    def search(self, text: str) -> list[HistoryEntry]:
        """Entries whose SQL or title contains ``text`` (case-insensitive)."""
        needle = _fold(text)
        return [e for e in self.entries if needle in _fold(e.sql) or needle in _fold(e.title)]

    def favorites(self) -> list[HistoryEntry]:
        """Entries marked as favourite."""
        return [e for e in self.entries if e.favorite]

    def set_favorite(self, entry: HistoryEntry, favorite: bool, title: str = "") -> None:
        """Mark/unmark a favourite and persist."""
        entry.favorite = favorite
        if title:
            entry.title = title
        self.save()

    def clear(self, keep_favorites: bool = True) -> None:
        """Remove entries (favourites are kept by default)."""
        self.entries = [e for e in self.entries if keep_favorites and e.favorite]
        self.save()
