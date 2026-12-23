"""Conditional formatting rules editor for one Browse Data table."""

from __future__ import annotations

from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QVBoxLayout,
    QWidget,
)

from app.core.cond_format import PRESET_COLORS, FormatRule
from app.ui.i18n import t


class _ColorButton(QPushButton):
    """Shows a colour; clicking opens a colour picker. Empty colour = default."""

    def __init__(self, color: str, allow_empty: bool) -> None:
        super().__init__()
        self._allow_empty = allow_empty
        self.color = color
        self.clicked.connect(self._on_clicked)
        self._refresh()

    def _refresh(self) -> None:
        if self.color:
            self.setText(self.color)
            text = "#000000" if QColor(self.color).lightness() > 128 else "#ffffff"
            self.setStyleSheet(f"background:{self.color}; color:{text};")
        else:
            self.setText(t("cf.default"))
            self.setStyleSheet("")

    def _on_clicked(self) -> None:
        initial = QColor(self.color) if self.color else QColor("#000000")
        color = QColorDialog.getColor(initial, self, t("cf.pick_color"))
        if color.isValid():
            self.color = color.name()
        elif self._allow_empty:
            self.color = ""
        self._refresh()


class CondFormatDialog(QDialog):
    """Edit the list of :class:`FormatRule` of a table (first matching rule wins)."""

    def __init__(self, table: str, columns: list[str], rules: list[FormatRule],
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("cf.title", table=table))
        self.resize(760, 380)
        self._columns = columns
        layout = QVBoxLayout(self)
        help_label = QLabel(t("cf.help"))
        help_label.setWordWrap(True)
        help_label.setObjectName("hintLabel")
        layout.addWidget(help_label)
        self.grid = QTableWidget(0, 5)
        self.grid.setHorizontalHeaderLabels([t("cf.column"), t("cf.condition"),
                                             t("cf.background"), t("cf.foreground"),
                                             t("cf.bold")])
        self.grid.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.grid.verticalHeader().setVisible(False)
        layout.addWidget(self.grid)
        buttons_row = QHBoxLayout()
        add = QPushButton(t("cf.add"))
        remove = QPushButton(t("cf.remove"))
        add.clicked.connect(lambda: self.add_rule())
        remove.clicked.connect(self._on_remove_clicked)
        buttons_row.addWidget(add)
        buttons_row.addWidget(remove)
        buttons_row.addStretch()
        layout.addLayout(buttons_row)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                                   | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        for rule in rules:
            self.add_rule(rule)
        if not rules:
            self.add_rule()

    def add_rule(self, rule: FormatRule | None = None) -> None:
        """Append a row (a new rule gets the next preset colour)."""
        row = self.grid.rowCount()
        if rule is None:
            rule = FormatRule(self._columns[0] if self._columns else "", "",
                              PRESET_COLORS[row % len(PRESET_COLORS)])
        self.grid.insertRow(row)
        combo = QComboBox()
        combo.addItems(self._columns)
        if rule.column in self._columns:
            combo.setCurrentText(rule.column)
        condition = QLineEdit(rule.condition)
        condition.setPlaceholderText(">100, =İzmir, 10~20, NULL, metin…")
        bold = QCheckBox()
        bold.setChecked(rule.bold)
        self.grid.setCellWidget(row, 0, combo)
        self.grid.setCellWidget(row, 1, condition)
        self.grid.setCellWidget(row, 2, _ColorButton(rule.background, allow_empty=False))
        self.grid.setCellWidget(row, 3, _ColorButton(rule.foreground, allow_empty=True))
        self.grid.setCellWidget(row, 4, bold)

    def _on_remove_clicked(self) -> None:
        row = self.grid.currentRow()
        self.grid.removeRow(row if row >= 0 else self.grid.rowCount() - 1)

    def rules(self) -> list[FormatRule]:
        """Rules with a non-empty condition, in display order."""
        result = []
        for row in range(self.grid.rowCount()):
            condition = self.grid.cellWidget(row, 1).text().strip()
            if not condition:
                continue
            result.append(FormatRule(
                self.grid.cellWidget(row, 0).currentText(), condition,
                self.grid.cellWidget(row, 2).color, self.grid.cellWidget(row, 3).color,
                self.grid.cellWidget(row, 4).isChecked(),
            ))
        return result
