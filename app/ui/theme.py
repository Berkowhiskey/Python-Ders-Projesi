"""Light / dark themes: Fusion palette + small QSS file + SQL editor colours."""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

log = logging.getLogger(__name__)
THEMES = ("light", "dark")
THEME_DIR = Path(__file__).resolve().parent.parent / "resources" / "themes"

LIGHT_EDITOR_COLORS = {
    "keyword": "#0033b3", "type": "#7a3e9d", "function": "#00627a", "string": "#067d17",
    "number": "#1750eb", "comment": "#8c8c8c", "identifier": "#871094",
    "line_bg": "#f5f5f5", "line_fg": "#999999", "current_line": "#fffbe0",
    "error_line": "#ffd6d6", "match": "#ffe58a",
}
DARK_EDITOR_COLORS = {
    "keyword": "#cc7832", "type": "#b294d6", "function": "#ffc66d", "string": "#8fbf6a",
    "number": "#6897bb", "comment": "#7f8790", "identifier": "#d39fd6",
    "line_bg": "#26292c", "line_fg": "#6c7177", "current_line": "#32363b",
    "error_line": "#5c2b2b", "match": "#6b5b1d",
}

_current = "light"


def light_palette() -> QPalette:
    """A fixed light Fusion palette (independent of the Windows dark mode setting)."""
    p = QPalette()
    text, window = QColor("#1b1b1b"), QColor("#efefef")
    roles = {
        QPalette.ColorRole.Window: window,
        QPalette.ColorRole.WindowText: text,
        QPalette.ColorRole.Base: QColor("#ffffff"),
        QPalette.ColorRole.AlternateBase: QColor("#f5f6f8"),
        QPalette.ColorRole.ToolTipBase: QColor("#ffffdc"),
        QPalette.ColorRole.ToolTipText: text,
        QPalette.ColorRole.PlaceholderText: QColor("#7f7f7f"),
        QPalette.ColorRole.Text: text,
        QPalette.ColorRole.Button: window,
        QPalette.ColorRole.ButtonText: text,
        QPalette.ColorRole.BrightText: QColor("#ffffff"),
        QPalette.ColorRole.Light: QColor("#ffffff"),
        QPalette.ColorRole.Midlight: QColor("#cacaca"),
        QPalette.ColorRole.Mid: QColor("#b8b8b8"),
        QPalette.ColorRole.Dark: QColor("#9f9f9f"),
        QPalette.ColorRole.Shadow: QColor("#767676"),
        QPalette.ColorRole.Highlight: QColor("#308cc6"),
        QPalette.ColorRole.HighlightedText: QColor("#ffffff"),
        QPalette.ColorRole.Link: QColor("#0b57d0"),
    }
    for role, color in roles.items():
        p.setColor(role, color)
    for role in (QPalette.ColorRole.Text, QPalette.ColorRole.WindowText,
                 QPalette.ColorRole.ButtonText):
        p.setColor(QPalette.ColorGroup.Disabled, role, QColor("#a0a0a0"))
    return p


def dark_palette() -> QPalette:
    """A dark Fusion palette."""
    p = QPalette()
    window, base, text = QColor("#2d2f33"), QColor("#1f2124"), QColor("#e3e3e3")
    disabled = QColor("#7d8187")
    roles = {
        QPalette.ColorRole.Window: window,
        QPalette.ColorRole.WindowText: text,
        QPalette.ColorRole.Base: base,
        QPalette.ColorRole.AlternateBase: QColor("#27292d"),
        QPalette.ColorRole.ToolTipBase: QColor("#3a3d42"),
        QPalette.ColorRole.ToolTipText: text,
        QPalette.ColorRole.PlaceholderText: QColor("#8b9097"),
        QPalette.ColorRole.Text: text,
        QPalette.ColorRole.Button: QColor("#35383d"),
        QPalette.ColorRole.ButtonText: text,
        QPalette.ColorRole.BrightText: QColor("#ff6b6b"),
        QPalette.ColorRole.Light: QColor("#484b51"),
        QPalette.ColorRole.Midlight: QColor("#3d4045"),
        QPalette.ColorRole.Mid: QColor("#5a5e65"),
        QPalette.ColorRole.Dark: QColor("#1a1b1e"),
        QPalette.ColorRole.Shadow: QColor("#111214"),
        QPalette.ColorRole.Highlight: QColor("#3d7bd9"),
        QPalette.ColorRole.HighlightedText: QColor("#ffffff"),
        QPalette.ColorRole.Link: QColor("#6aa6ff"),
    }
    for role, color in roles.items():
        p.setColor(role, color)
    for role in (QPalette.ColorRole.Text, QPalette.ColorRole.WindowText,
                 QPalette.ColorRole.ButtonText):
        p.setColor(QPalette.ColorGroup.Disabled, role, disabled)
    p.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Base, window)
    return p


def current_theme() -> str:
    """Name of the active theme."""
    return _current


def is_dark() -> bool:
    """True when the dark theme is active."""
    return _current == "dark"


def editor_colors() -> dict[str, str]:
    """SQL editor colour scheme of the active theme."""
    return dict(DARK_EDITOR_COLORS if is_dark() else LIGHT_EDITOR_COLORS)


def load_stylesheet(name: str) -> str:
    """Contents of ``resources/themes/<name>.qss`` (empty if missing)."""
    try:
        return (THEME_DIR / f"{name}.qss").read_text(encoding="utf-8")
    except OSError as exc:
        log.warning("theme stylesheet not loaded: %s", exc)
        return ""


def apply_theme(name: object, app: QApplication | None = None) -> str:
    """Activate a theme ('light' or 'dark') for the whole application; returns its name."""
    global _current
    app = app or QApplication.instance()
    theme = name if name in THEMES else "light"
    hints = app.styleHints()
    if hasattr(hints, "setColorScheme"):  # Qt 6.8+: keep native parts in step
        hints.setColorScheme(Qt.ColorScheme.Dark if theme == "dark" else Qt.ColorScheme.Light)
    palette = dark_palette() if theme == "dark" else light_palette()
    if app.palette() != palette:
        app.setPalette(palette)
    stylesheet = load_stylesheet(theme)
    if app.styleSheet() != stylesheet:  # re-polishing every widget is expensive
        app.setStyleSheet(stylesheet)
    _current = str(theme)
    return _current
