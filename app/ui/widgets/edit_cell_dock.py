"""Edit Database Cell dock: Text / Hex / Image modes, NULL, import/export file."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFontDatabase, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QComboBox,
    QDockWidget,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.ui.i18n import t
from app.ui.models.cell_format import is_blob, is_image

MODE_TEXT, MODE_HEX, MODE_IMAGE = range(3)
MAX_HEX_PREVIEW = 64 * 1024


def hex_dump(data: bytes) -> str:
    """Hex representation, 16 bytes per line."""
    return "\n".join(
        " ".join(f"{b:02X}" for b in data[i : i + 16]) for i in range(0, len(data), 16)
    )


def parse_hex(text: str) -> bytes:
    """Parse hex digits (whitespace ignored); raises ValueError on bad input."""
    digits = re.sub(r"\s+", "", text)
    return bytes.fromhex(digits)


class EditCellDock(QDockWidget):
    """Shows the current Browse Data cell and lets the user change it."""

    value_applied = Signal(object)  # new value: str, bytes or None

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(t("dock.edit_cell"), parent)
        self.setObjectName("EditCellDock")
        self._value: Any = None
        self._editable = False
        self._has_cell = False

        body = QWidget()
        layout = QVBoxLayout(body)
        top = QHBoxLayout()
        top.addWidget(QLabel(t("editcell.mode")))
        self.mode_combo = QComboBox()
        self.mode_combo.addItems([t("editcell.text"), t("editcell.hex"), t("editcell.image")])
        self.mode_combo.currentIndexChanged.connect(self._on_mode_changed)
        top.addWidget(self.mode_combo)
        top.addStretch()
        self.info_label = QLabel()
        top.addWidget(self.info_label)
        layout.addLayout(top)

        self.stack = QStackedWidget()
        self.text_edit = QPlainTextEdit()
        self.hex_edit = QPlainTextEdit()
        self.hex_edit.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self.image_label = QLabel()
        self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.image_label)
        for widget in (self.text_edit, self.hex_edit, scroll):
            self.stack.addWidget(widget)
        layout.addWidget(self.stack, 1)

        buttons = QHBoxLayout()
        self.import_button = QPushButton(t("editcell.import"))
        self.export_button = QPushButton(t("editcell.export"))
        self.null_button = QPushButton(t("editcell.set_null"))
        self.apply_button = QPushButton(t("editcell.apply"))
        self.apply_button.setToolTip("Ctrl+Return")
        apply_shortcut = QShortcut(QKeySequence("Ctrl+Return"), self, self._on_apply_clicked)
        apply_shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.import_button.clicked.connect(self._on_import_clicked)
        self.export_button.clicked.connect(self._on_export_clicked)
        self.null_button.clicked.connect(self._on_null_clicked)
        self.apply_button.clicked.connect(self._on_apply_clicked)
        buttons.addWidget(self.import_button)
        buttons.addWidget(self.export_button)
        buttons.addStretch()
        layout.addLayout(buttons)
        actions = QHBoxLayout()
        actions.addWidget(self.null_button)
        actions.addStretch()
        actions.addWidget(self.apply_button)
        layout.addLayout(actions)
        self.setWidget(body)
        self.clear()

    # ------------------------------------------------------------------ public API
    def clear(self) -> None:
        """No cell selected."""
        self._has_cell = False
        self.set_value(None, editable=False)
        self._has_cell = False
        self.info_label.setText(t("editcell.no_cell"))
        self._update_buttons()

    def set_value(self, value: Any, editable: bool) -> None:
        """Show a cell value; ``editable`` False makes the panel read-only."""
        self._value = value
        self._editable = editable
        self._has_cell = True
        if is_blob(value):
            data = bytes(value)
            self.text_edit.setPlainText(data[:MAX_HEX_PREVIEW].decode("utf-8", "replace"))
            self.hex_edit.setPlainText(hex_dump(data[:MAX_HEX_PREVIEW]))
            mode = MODE_IMAGE if is_image(data) else MODE_HEX
            self.info_label.setText(t("editcell.info_blob", n=len(data)))
        else:
            text = "" if value is None else str(value)
            self.text_edit.setPlainText(text)
            self.hex_edit.setPlainText(hex_dump(text.encode("utf-8")[:MAX_HEX_PREVIEW]))
            mode = MODE_TEXT
            type_name = "NULL" if value is None else type(value).__name__.upper()
            self.info_label.setText(t("editcell.info_text", type=type_name, n=len(text)))
        self.text_edit.setPlaceholderText("NULL" if value is None else "")
        self._show_image(value)
        self.mode_combo.blockSignals(True)
        self.mode_combo.setCurrentIndex(mode)
        self.mode_combo.blockSignals(False)
        self.stack.setCurrentIndex(mode)
        self._update_buttons()

    # ------------------------------------------------------------------ internals
    def _show_image(self, value: Any) -> None:
        pixmap = QPixmap()
        if is_blob(value) and pixmap.loadFromData(bytes(value)):
            if pixmap.width() < 64:
                pixmap = pixmap.scaled(pixmap.width() * 4, pixmap.height() * 4)
            self.image_label.setPixmap(pixmap)
        else:
            self.image_label.setPixmap(QPixmap())
            self.image_label.setText(t("editcell.not_image"))

    def _preview_truncated(self) -> bool:
        """True if the editors show only the first part of a large BLOB."""
        return is_blob(self._value) and len(self._value) > MAX_HEX_PREVIEW

    def _update_buttons(self) -> None:
        for widget in (self.apply_button, self.null_button, self.import_button):
            widget.setEnabled(self._editable)
        self.export_button.setEnabled(self._has_cell and self._value is not None)
        # Editing a truncated preview would silently cut the BLOB: only import/NULL allowed.
        locked = not self._editable or self._preview_truncated()
        self.text_edit.setReadOnly(locked)
        self.hex_edit.setReadOnly(locked)
        if self._preview_truncated():
            self.apply_button.setEnabled(False)

    def _on_mode_changed(self, mode: int) -> None:
        self.stack.setCurrentIndex(mode)

    def current_editor_value(self) -> Any:
        """Value according to the active mode (raises ValueError for bad hex)."""
        mode = self.mode_combo.currentIndex()
        if mode == MODE_HEX:
            return parse_hex(self.hex_edit.toPlainText())
        if mode == MODE_IMAGE:
            return self._value
        text = self.text_edit.toPlainText()
        if self._value is None and text == "":
            return None
        return text

    def _on_apply_clicked(self) -> None:
        if not self._editable or self._preview_truncated():
            return
        try:
            value = self.current_editor_value()
        except ValueError:
            QMessageBox.warning(self, t("app.error"), t("editcell.bad_hex"))
            return
        self.value_applied.emit(value)

    def _on_null_clicked(self) -> None:
        if self._editable:
            self.value_applied.emit(None)

    def _on_import_clicked(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, t("editcell.import"))
        if not path:
            return
        try:
            data = Path(path).read_bytes()
        except OSError as exc:
            QMessageBox.critical(self, t("app.error"), str(exc))
            return
        try:
            value: Any = data.decode("utf-8") if not is_image(data) and b"\x00" not in data \
                else data
        except UnicodeDecodeError:
            value = data
        self.value_applied.emit(value)

    def _on_export_clicked(self) -> None:
        if self._value is None:
            return
        suffix = ".png" if is_image(self._value) else (".bin" if is_blob(self._value) else ".txt")
        path, _ = QFileDialog.getSaveFileName(self, t("editcell.export"), "cell" + suffix)
        if not path:
            return
        try:
            if is_blob(self._value):
                Path(path).write_bytes(bytes(self._value))
            else:
                Path(path).write_text(str(self._value), encoding="utf-8")
        except OSError as exc:
            QMessageBox.critical(self, t("app.error"), str(exc))
