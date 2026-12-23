"""Browse Data tab: lazy-loaded grid with per-column filters, sorting and editing."""

from __future__ import annotations

import sqlite3
from typing import Any

from PySide6.QtCore import QItemSelectionModel, QModelIndex, Qt, Signal
from PySide6.QtGui import QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from app.core import schema
from app.core.database import DatabaseManager
from app.ui.i18n import t
from app.ui.models.cell_format import is_blob
from app.ui.models.sqlite_table_model import SqliteTableModel
from app.ui.widgets.filter_header import FilterHeader


EDIT_TRIGGERS = (QAbstractItemView.EditTrigger.DoubleClicked
                 | QAbstractItemView.EditTrigger.EditKeyPressed
                 | QAbstractItemView.EditTrigger.AnyKeyPressed)


class BrowseTab(QWidget):
    """Shows one table or view at a time."""

    current_cell_changed = Signal(object, bool)  # value, editable
    cell_cleared = Signal()
    status_message = Signal(str)

    def __init__(self, db: DatabaseManager, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._db = db
        layout = QVBoxLayout(self)
        bar = QHBoxLayout()
        bar.addWidget(QLabel(t("browse.table")))
        self.table_combo = QComboBox()
        self.table_combo.setMinimumWidth(220)
        self.table_combo.currentIndexChanged.connect(self._on_table_changed)
        bar.addWidget(self.table_combo)
        self.refresh_button = QPushButton(t("browse.refresh"))
        self.refresh_button.setToolTip("F5")
        self.clear_filters_button = QPushButton(t("browse.clear_filters"))
        self.insert_button = QPushButton(t("browse.insert"))
        self.delete_button = QPushButton(t("browse.delete"))
        self.refresh_button.clicked.connect(self.reload)
        self.clear_filters_button.clicked.connect(self._on_clear_filters_clicked)
        self.insert_button.clicked.connect(self._on_insert_clicked)
        self.delete_button.clicked.connect(self._on_delete_clicked)
        for button in (self.refresh_button, self.clear_filters_button, self.insert_button,
                       self.delete_button):
            bar.addWidget(button)
        bar.addStretch()
        self.count_label = QLabel()
        bar.addWidget(self.count_label)
        layout.addLayout(bar)

        self.model = SqliteTableModel(db, self)
        self.model.error_occurred.connect(self._on_model_error)
        self.model.total_changed.connect(self._on_total_changed)
        self.model.dataChanged.connect(lambda *_: self._emit_current_cell())
        self.view = QTableView()
        self.header = FilterHeader(self.view)
        self.view.setHorizontalHeader(self.header)
        self.view.setModel(self.model)
        self.view.setSortingEnabled(True)
        self.view.horizontalHeader().setSortIndicatorShown(True)
        self.view.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectItems)
        self.view.verticalHeader().setDefaultSectionSize(24)
        self.view.selectionModel().currentChanged.connect(self._on_current_changed)
        self.header.filters_changed.connect(self._on_filters_changed)
        layout.addWidget(self.view)
        copy = QShortcut(QKeySequence.StandardKey.Copy, self.view, self._copy_selection)
        copy.setContext(Qt.ShortcutContext.WidgetShortcut)
        refresh = QShortcut(QKeySequence(Qt.Key.Key_F5), self, self.reload)
        refresh.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self._update_buttons()

    # ------------------------------------------------------------------ tables
    def current_table(self) -> str | None:
        """The table or view currently shown."""
        return self.model.table

    def refresh_tables(self) -> None:
        """Reload the table list after a schema change; keep the current table if it exists."""
        current = self.table_combo.currentText()
        self.table_combo.blockSignals(True)
        self.table_combo.clear()
        names: list[str] = []
        if self._db.is_open:
            try:
                objects = schema.list_objects(self._db)
            except sqlite3.Error:
                objects = []
            for obj in objects:
                if obj.type in ("table", "view"):
                    names.append(obj.name)
                    self.table_combo.addItem(obj.name, obj.type)
        self.table_combo.blockSignals(False)
        if current in names:
            self.table_combo.setCurrentIndex(names.index(current))
            self._show_table(current, keep_filters=True)
        elif names:
            self.table_combo.setCurrentIndex(0)
            self._show_table(names[0])
        else:
            self._show_table(None)

    def select_table(self, name: str) -> None:
        """Switch to ``name`` (e.g. from the Structure tab)."""
        index = self.table_combo.findText(name)
        if index >= 0:
            if index == self.table_combo.currentIndex():
                self.reload()
            else:
                self.table_combo.setCurrentIndex(index)

    def _on_table_changed(self, index: int) -> None:
        self._show_table(self.table_combo.itemText(index) if index >= 0 else None)

    def _show_table(self, name: str | None, keep_filters: bool = False) -> None:
        old_filters = self.model.query.filters if keep_filters and self.model.query else {}
        old_sort = self.model.query.sort if keep_filters and self.model.query else []
        self.model.set_table(name)
        self.header.set_filter_count(len(self.model.columns))
        if keep_filters and (old_filters or old_sort):
            valid = set(self.model.columns)
            self.model.query.filters = {k: v for k, v in old_filters.items() if k in valid}
            self.model.query.sort = [s for s in old_sort if s[0] in valid]
            self.model.reload()
            for i, col in enumerate(self.model.columns):
                if col in self.model.query.filters:
                    self.header.set_filter_text(i, self.model.query.filters[col])
        else:
            self.view.horizontalHeader().setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
        self.view.resizeColumnsToContents()
        for col in range(self.model.columnCount()):
            if self.view.columnWidth(col) > 300:
                self.view.setColumnWidth(col, 300)
        self._update_buttons()
        self.cell_cleared.emit()

    def reload(self) -> None:
        """Re-read the current table (keeping filters and sort)."""
        if self.model.table:
            self.model.reload()
            self.cell_cleared.emit()

    # ------------------------------------------------------------------ editing
    def _update_buttons(self) -> None:
        editable = self.model.editable
        has_table = self.model.table is not None
        self.insert_button.setEnabled(editable)
        self.delete_button.setEnabled(editable)
        self.refresh_button.setEnabled(has_table)
        self.clear_filters_button.setEnabled(has_table)
        self.view.setEditTriggers(EDIT_TRIGGERS if editable
                                  else QAbstractItemView.EditTrigger.NoEditTriggers)

    def _on_insert_clicked(self) -> None:
        row = self.model.insert_row()
        if row is not None:
            index = self.model.index(row, 0)
            self.view.scrollTo(index)
            self.view.setCurrentIndex(index)

    def _on_delete_clicked(self) -> None:
        rows = sorted({i.row() for i in self.view.selectionModel().selectedIndexes()})
        if not rows:
            current = self.view.currentIndex()
            if not current.isValid():
                return
            rows = [current.row()]
        answer = QMessageBox.question(
            self, t("browse.delete"), t("browse.confirm_delete", n=len(rows))
        )
        if answer == QMessageBox.StandardButton.Yes:
            deleted = self.model.delete_rows(rows)
            self.status_message.emit(t("browse.deleted", n=deleted))

    def apply_cell_value(self, value: Any) -> None:
        """Write a value coming from the Edit Cell dock into the current cell."""
        index = self.view.currentIndex()
        if index.isValid() and self.model.editable:
            self.model.set_cell_value(index.row(), index.column(), value)

    def _on_current_changed(self, current: QModelIndex, _previous: QModelIndex) -> None:
        self._emit_current_cell(current)

    def _emit_current_cell(self, index: QModelIndex | None = None) -> None:
        index = index if index is not None else self.view.currentIndex()
        if index.isValid() and index.row() < self.model.rowCount():
            self.current_cell_changed.emit(
                self.model.value(index.row(), index.column()), self.model.editable
            )
        else:
            self.cell_cleared.emit()

    # ------------------------------------------------------------------ filters
    def _on_filters_changed(self, filters: dict[int, str]) -> None:
        columns = self.model.columns
        self.model.set_filters({columns[i]: text for i, text in filters.items()
                                if i < len(columns)})
        self.cell_cleared.emit()

    def _on_clear_filters_clicked(self) -> None:
        self.header.clear_filters()

    def _on_total_changed(self, total: int) -> None:
        self.count_label.setText(t("browse.rows", n=total) if self.model.table else "")
        if self.model.table:
            self.status_message.emit(t("browse.rows", n=total))

    def _on_model_error(self, message: str) -> None:
        QMessageBox.critical(self, t("app.error"), message)

    def _copy_selection(self) -> None:
        indexes = sorted(self.view.selectionModel().selectedIndexes(),
                         key=lambda i: (i.row(), i.column()))
        if not indexes:
            return
        lines: dict[int, list[str]] = {}
        for index in indexes:
            value = self.model.value(index.row(), index.column())
            text = "" if value is None else ("<BLOB>" if is_blob(value) else str(value))
            lines.setdefault(index.row(), []).append(text)
        QGuiApplication.clipboard().setText("\n".join("\t".join(v) for v in lines.values()))

    def select_cell(self, row: int, column: int) -> None:
        """Programmatically select a cell (used by tests / smoke test)."""
        index = self.model.index(row, column)
        self.view.selectionModel().setCurrentIndex(
            index, QItemSelectionModel.SelectionFlag.ClearAndSelect
        )
