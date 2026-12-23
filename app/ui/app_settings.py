"""Access to the persistent application settings (UI layer only)."""

from __future__ import annotations

from PySide6.QtCore import QSettings


def settings() -> QSettings:
    """Application settings store."""
    return QSettings("PyDBBrowser", "PyDBBrowser")
