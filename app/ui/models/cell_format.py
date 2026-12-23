"""Shared display helpers for grid cells (NULL, BLOB, numbers, images)."""

from __future__ import annotations

import math
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPixmap

from app.ui.i18n import t

IMAGE_SIGNATURES = (b"\x89PNG", b"\xff\xd8\xff", b"GIF87a", b"GIF89a", b"BM")
NULL_COLOR = QColor(150, 150, 150)
BLOB_COLOR = QColor(128, 128, 196)
MAX_DISPLAY_CHARS = 500


def is_blob(value: Any) -> bool:
    """True for bytes-like values."""
    return isinstance(value, (bytes, bytearray, memoryview))


def is_image(value: Any) -> bool:
    """True if a BLOB starts with a known image signature."""
    return is_blob(value) and bytes(value[:8]).startswith(IMAGE_SIGNATURES)


def display_text(value: Any, null_text: str = "NULL") -> str:
    """Text shown in a grid cell; BLOBs are never dumped with str()."""
    if value is None:
        return null_text
    if is_blob(value):
        key = "cell.blob_image" if is_image(value) else "cell.blob"
        return t(key, n=len(value))
    if isinstance(value, float):
        if math.isfinite(value) and value == int(value) and abs(value) < 1e15:
            return f"{value:.1f}"
        return format(value, ".15g")  # hides binary noise such as 5583.849999999999
    text = str(value)
    if len(text) > MAX_DISPLAY_CHARS:
        text = text[:MAX_DISPLAY_CHARS] + "…"
    return text.replace("\n", " ⏎ ") if "\n" in text else text


def cell_role_data(value: Any, role: int, null_text: str = "NULL") -> Any:
    """Common ``data()`` implementation for display-related roles."""
    if role == Qt.ItemDataRole.DisplayRole:
        return display_text(value, null_text)
    if role == Qt.ItemDataRole.ForegroundRole:
        if value is None:
            return QBrush(NULL_COLOR)
        if is_blob(value):
            return QBrush(BLOB_COLOR)
        return None
    if role == Qt.ItemDataRole.FontRole and (value is None or is_blob(value)):
        font = QFont()
        font.setItalic(True)
        return font
    if role == Qt.ItemDataRole.TextAlignmentRole and isinstance(value, (int, float)) \
            and not isinstance(value, bool):
        return int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    if role == Qt.ItemDataRole.ToolTipRole and isinstance(value, str) and len(value) > 60:
        return value[:2000]
    return None


_thumb_cache: dict[int, QPixmap] = {}


def thumbnail(value: bytes, size: int = 16) -> QPixmap | None:
    """Small pixmap for an image BLOB (cached by content hash)."""
    key = hash(bytes(value))
    if key not in _thumb_cache:
        pixmap = QPixmap()
        if not pixmap.loadFromData(bytes(value)):
            return None
        if len(_thumb_cache) > 500:
            _thumb_cache.clear()
        _thumb_cache[key] = pixmap.scaled(
            size, size, Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
    return _thumb_cache[key]
