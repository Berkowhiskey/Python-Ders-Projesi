"""Create Index dialog: table, columns with ASC/DESC, UNIQUE, partial WHERE, SQL preview."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.core.table_ops import IndexDef, build_create_index_sql
from app.ui.i18n import t
from app.ui.widgets.sql_editor import SqlEditor


class CreateIndexDialog(QDialog):
    """Build a CREATE INDEX statement."""

    def __init__(self, tables: dict[str, list[str]], table: str = "",
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._tables = tables
        self.setWindowTitle(t("dlg.create_index"))
        self.resize(560, 560)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.name_edit = QLineEdit()
        self.table_combo = QComboBox()
        self.table_combo.addItems(list(tables))
        self.unique_check = QCheckBox(t("dlg.unique"))
        self.where_edit = QLineEdit()
        self.where_edit.setPlaceholderText(t("dlg.where_placeholder"))
        form.addRow(t("dlg.index_name"), self.name_edit)
        form.addRow(t("dlg.table"), self.table_combo)
        form.addRow("", self.unique_check)
        form.addRow(t("dlg.where"), self.where_edit)
        layout.addLayout(form)
        layout.addWidget(QLabel(t("dlg.index_columns")))
        self.columns = QTableWidget(0, 2)
        self.columns.setHorizontalHeaderLabels([t("col.name"), t("dlg.order")])
        self.columns.setColumnWidth(0, 300)
        self.columns.itemChanged.connect(self._update_preview)
        layout.addWidget(self.columns, 1)
        self.preview = SqlEditor()
        self.preview.setReadOnly(True)
        self.preview.setMaximumHeight(110)
        layout.addWidget(self.preview)
        self.button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)
        layout.addWidget(self.button_box)

        self.name_edit.textChanged.connect(self._update_preview)
        self.unique_check.toggled.connect(self._update_preview)
        self.where_edit.textChanged.connect(self._update_preview)
        self.table_combo.currentTextChanged.connect(self._on_table_changed)
        if table and table in tables:
            self.table_combo.setCurrentText(table)
        self._on_table_changed(self.table_combo.currentText())

    def _on_table_changed(self, table: str) -> None:
        self.columns.blockSignals(True)
        names = self._tables.get(table, [])
        self.columns.setRowCount(len(names))
        for row, name in enumerate(names):
            item = QTableWidgetItem(name)
            item.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
            item.setCheckState(Qt.CheckState.Unchecked)
            self.columns.setItem(row, 0, item)
            order = QComboBox()
            order.addItems(["ASC", "DESC"])
            order.currentTextChanged.connect(self._update_preview)
            self.columns.setCellWidget(row, 1, order)
        self.columns.blockSignals(False)
        if table and not self.name_edit.isModified():
            self.name_edit.setText(f"idx_{table}")
        self._update_preview()

    def index_def(self) -> IndexDef:
        """The index described by the dialog."""
        cols = []
        for row in range(self.columns.rowCount()):
            item = self.columns.item(row, 0)
            if item.checkState() == Qt.CheckState.Checked:
                cols.append((item.text(), self.columns.cellWidget(row, 1).currentText()))
        return IndexDef(
            name=self.name_edit.text().strip(),
            table=self.table_combo.currentText(),
            columns=cols,
            unique=self.unique_check.isChecked(),
            where=self.where_edit.text().strip() or None,
        )

    def _update_preview(self, *_args) -> None:
        index = self.index_def()
        valid = bool(index.name and index.table and index.columns)
        self.preview.setPlainText(build_create_index_sql(index) + ";" if index.columns
                                  else t("dlg.select_columns"))
        self.button_box.button(QDialogButtonBox.StandardButton.Ok).setEnabled(valid)
