"""Edit Pragmas tab."""

from __future__ import annotations

import sqlite3
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from app.core import pragmas
from app.core.database import DatabaseManager
from app.ui.i18n import t


class PragmasTab(QWidget):
    """Form with one editor per supported pragma and Save / Undo buttons."""

    status_message = Signal(str)

    def __init__(self, db: DatabaseManager, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._db = db
        self._loaded: dict[str, Any] = {}
        self._editors: dict[str, QWidget] = {}
        layout = QVBoxLayout(self)
        form = QFormLayout()
        for definition in pragmas.PRAGMAS:
            if definition.kind == "bool":
                editor: QWidget = QCheckBox()
            elif definition.kind == "enum":
                editor = QComboBox()
                editor.addItems(list(definition.options))
            elif definition.kind == "int":
                editor = QSpinBox()
                editor.setRange(-2_000_000_000, 2_000_000_000)
            else:
                editor = QLabel()
            editor.setToolTip(t(f"pragma.{definition.name}.help"))
            self._editors[definition.name] = editor
            label = QLabel(f"{t(f'pragma.{definition.name}')}  ({definition.name})")
            label.setToolTip(t(f"pragma.{definition.name}.help"))
            form.addRow(label, editor)
        layout.addLayout(form)
        buttons = QHBoxLayout()
        self.save_button = QPushButton(t("pragma.save"))
        self.undo_button = QPushButton(t("pragma.undo"))
        self.save_button.clicked.connect(self._on_save_clicked)
        self.undo_button.clicked.connect(self.refresh)
        buttons.addWidget(self.save_button)
        buttons.addWidget(self.undo_button)
        buttons.addStretch()
        layout.addLayout(buttons)
        note = QLabel(t("pragma.note"))
        note.setWordWrap(True)
        note.setObjectName("hintLabel")
        layout.addWidget(note)
        layout.addStretch()
        self.refresh()

    def refresh(self) -> None:
        """Read pragma values from the database into the form."""
        enabled = self._db.is_open
        self.setEnabled(enabled)
        if not enabled:
            self._loaded = {}
            return
        try:
            self._loaded = pragmas.get_pragmas(self._db)
        except sqlite3.Error as exc:
            QMessageBox.critical(self, t("app.error"), str(exc))
            return
        for name, value in self._loaded.items():
            editor = self._editors[name]
            if isinstance(editor, QCheckBox):
                editor.setChecked(bool(value))
            elif isinstance(editor, QComboBox):
                # SQLite answers "delete" while the choices are "DELETE": match ignoring case
                index = editor.findText(str(value), Qt.MatchFlag.MatchFixedString)
                if index < 0:
                    editor.addItem(str(value))
                    index = editor.count() - 1
                editor.setCurrentIndex(index)
            elif isinstance(editor, QSpinBox):
                editor.setValue(int(value or 0))
            elif isinstance(editor, QLabel):
                editor.setText(str(value))

    def _editor_value(self, name: str) -> Any:
        editor = self._editors[name]
        if isinstance(editor, QCheckBox):
            return editor.isChecked()
        if isinstance(editor, QComboBox):
            return editor.currentText()
        if isinstance(editor, QSpinBox):
            return editor.value()
        return self._loaded.get(name)

    def changed_values(self) -> dict[str, Any]:
        """Pragmas whose editor value differs from the database."""
        def differs(name: str) -> bool:
            new, old = self._editor_value(name), self._loaded.get(name)
            if isinstance(new, str) and isinstance(old, str):
                return new.upper() != old.upper()
            return new != old

        return {p.name: self._editor_value(p.name) for p in pragmas.PRAGMAS
                if p.kind != "readonly" and differs(p.name)}

    def _on_save_clicked(self) -> None:
        changes = self.changed_values()
        if not changes:
            return
        needs_commit = any(pragmas.PRAGMA_BY_NAME[n].needs_no_transaction for n in changes)
        if needs_commit and self._db.in_transaction:
            answer = QMessageBox.question(self, t("app.name"), t("msg.commit_first_pragma"))
            if answer != QMessageBox.StandardButton.Yes:
                return
            self._db.commit()
        errors = []
        for name, value in changes.items():
            try:
                pragmas.set_pragma(self._db, name, value)
            except (sqlite3.Error, ValueError, RuntimeError) as exc:
                errors.append(f"{name}: {exc}")
        self.refresh()
        if errors:
            QMessageBox.warning(self, t("app.error"), "\n".join(errors))
        else:
            self.status_message.emit(t("pragma.saved"))
