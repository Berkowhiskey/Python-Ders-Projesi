"""Tools > Generate Test Data dialog (F30)."""

from __future__ import annotations

import random
import sqlite3

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.core import fake_data
from app.core.database import DatabaseManager
from app.ui.i18n import t
from app.ui.models.cell_format import display_text

PREVIEW_ROWS = 6


class FakeDataDialog(QDialog):
    """Choose a table and a row count; shows a preview of generated rows."""

    def __init__(self, db: DatabaseManager, tables: list[str], current: str = "",
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._db = db
        self.setWindowTitle(t("fake.title"))
        self.resize(820, 420)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.table_combo = QComboBox()
        self.table_combo.addItems(tables)
        if current in tables:
            self.table_combo.setCurrentText(current)
        self.count_spin = QSpinBox()
        self.count_spin.setRange(1, 100_000)
        self.count_spin.setValue(100)
        self.count_spin.setSingleStep(100)
        form.addRow(t("dlg.table"), self.table_combo)
        form.addRow(t("fake.count"), self.count_spin)
        layout.addLayout(form)
        self.plan_label = QLabel()
        self.plan_label.setObjectName("hintLabel")
        self.plan_label.setWordWrap(True)
        layout.addWidget(self.plan_label)
        self.preview = QTableWidget()
        self.preview.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.preview)
        regenerate = QPushButton(t("fake.regenerate"))
        regenerate.clicked.connect(self.refresh_preview)
        note = QLabel(t("fake.note"))
        note.setObjectName("hintLabel")
        note.setWordWrap(True)
        layout.addWidget(note)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                                   | QDialogButtonBox.StandardButton.Cancel)
        buttons.addButton(regenerate, QDialogButtonBox.ButtonRole.ActionRole)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText(t("fake.generate"))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        self.ok_button = buttons.button(QDialogButtonBox.StandardButton.Ok)
        layout.addWidget(buttons)
        self.table_combo.currentIndexChanged.connect(lambda _i: self.refresh_preview())
        self.refresh_preview()

    def table(self) -> str:
        """Selected table."""
        return self.table_combo.currentText()

    def count(self) -> int:
        """Number of rows to generate."""
        return self.count_spin.value()

    def refresh_preview(self) -> None:
        """Show a few generated rows and the generator chosen for each column."""
        table = self.table()
        self.preview.clear()
        if not table:
            self.ok_button.setEnabled(False)
            return
        try:
            plan = fake_data.plan_table(self._db, table)
        except sqlite3.Error as exc:
            self.plan_label.setText(str(exc))
            self.ok_button.setEnabled(False)
            return
        rows = fake_data.generate_rows(plan, PREVIEW_ROWS, random.Random())
        self.preview.setColumnCount(len(plan.columns))
        self.preview.setRowCount(len(rows))
        self.preview.setHorizontalHeaderLabels(
            [f"{c.name}\n({t('fake.fk') if c.choices is not None else t('fake.kind.' + c.kind)})"
             for c in plan.columns])
        for r, row in enumerate(rows):
            for c, value in enumerate(row):
                self.preview.setItem(r, c, QTableWidgetItem(display_text(value)))
        self.preview.resizeColumnsToContents()
        if plan.missing_parents:
            self.plan_label.setText(t("fake.missing_parent",
                                      tables=", ".join(sorted(set(plan.missing_parents)))))
            self.ok_button.setEnabled(False)
        else:
            self.plan_label.setText(t("fake.plan", n=len(plan.columns)))
            self.ok_button.setEnabled(True)
