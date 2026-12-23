"""User preferences (F29) stored in QSettings and applied by the main window."""

from __future__ import annotations

from dataclasses import dataclass, fields

from app.core.import_export import CSV_ENCODINGS
from app.ui.app_settings import settings

LIMITS = {
    "editor_font_size": (7, 32),
    "ui_font_size": (0, 24),  # 0 = system default
    "chunk_size": (100, 50_000),
}


@dataclass
class Preferences:
    """Values of the Preferences dialog."""

    editor_font_size: int = 11
    ui_font_size: int = 0
    csv_encoding: str = "utf-8"
    chunk_size: int = 1000
    null_text: str = "NULL"

    def normalized(self) -> Preferences:
        """A copy with every value clamped to a valid range."""
        values = {}
        for name, (low, high) in LIMITS.items():
            try:
                number = int(getattr(self, name))
            except (TypeError, ValueError):
                number = getattr(Preferences(), name)
            values[name] = max(low, min(high, number))
        encoding = self.csv_encoding if self.csv_encoding in CSV_ENCODINGS else "utf-8"
        null_text = str(self.null_text)[:20] or "NULL"
        return Preferences(values["editor_font_size"], values["ui_font_size"], encoding,
                           values["chunk_size"], null_text)


_current: Preferences | None = None


def load() -> Preferences:
    """Read preferences from QSettings."""
    store = settings()
    default = Preferences()
    values = {f.name: store.value(f"preferences/{f.name}", getattr(default, f.name))
              for f in fields(Preferences)}
    return Preferences(**values).normalized()


def current() -> Preferences:
    """The active preferences (loaded once)."""
    global _current
    if _current is None:
        _current = load()
    return _current


def save(prefs: Preferences) -> Preferences:
    """Validate, store and activate preferences."""
    global _current
    prefs = prefs.normalized()
    store = settings()
    for f in fields(Preferences):
        store.setValue(f"preferences/{f.name}", getattr(prefs, f.name))
    _current = prefs
    return prefs


def reset_cache() -> None:
    """Forget the cached preferences (used when settings change underneath, e.g. tests)."""
    global _current
    _current = None
