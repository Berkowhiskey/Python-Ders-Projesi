"""Simple dialog that shows a message and an optional result table (Tools menu)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)


class ResultsDialog(QDialog):
    """Message + table of rows."""

    def __init__(self, title: str, message: str, columns: Sequence[str] = (),
                 rows: Sequence[Sequence[Any]] = (), parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(640, 400 if rows else 160)
        layout = QVBoxLayout(self)
        label = QLabel(message)
        label.setWordWrap(True)
        layout.addWidget(label)
        if columns and rows:
            table = QTableWidget(len(rows), len(columns))
            table.setHorizontalHeaderLabels(list(columns))
            for r, row in enumerate(rows):
                for c, value in enumerate(row):
                    table.setItem(r, c, QTableWidgetItem("NULL" if value is None else str(value)))
            table.resizeColumnsToContents()
            layout.addWidget(table, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
