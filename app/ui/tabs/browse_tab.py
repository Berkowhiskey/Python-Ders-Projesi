"""Browse Data tab: lazy-loaded grid with per-column filters, sorting and editing."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from typing import Any

from PySide6.QtCore import QItemSelectionModel, QModelIndex, Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QLabel,
    QMessageBox,
    QSizePolicy,
    QTableView,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from app.core import browse, schema
from app.core.cond_format import FormatRule, rules_from_json, rules_to_json
from app.core.database import DatabaseManager
from app.ui import preferences
from app.ui.app_settings import settings
from app.ui.dialogs.cond_format_dialog import CondFormatDialog
from app.ui.i18n import t
from app.ui.models.sqlite_table_model import SqliteTableModel
from app.ui.widgets.filter_header import FilterHeader
from app.ui.widgets.grid_copy import copy_as_tsv, install_copy_menu

EDIT_TRIGGERS = (QAbstractItemView.EditTrigger.DoubleClicked
                 | QAbstractItemView.EditTrigger.EditKeyPressed
                 | QAbstractItemView.EditTrigger.AnyKeyPressed)


class BrowseTab(QWidget):
    """Shows one table or view at a time."""

    current_cell_changed = Signal(object, bool)  # value, editable
    fake_data_requested = Signal(str)  # table name
    close_requested = Signal()  # extra panes of the Browse area (F31)
    cell_cleared = Signal()
    status_message = Signal(str)

    def __init__(self, db: DatabaseManager, parent: QWidget | None = None,
                 closable: bool = False) -> None:
        super().__init__(parent)
        self._db = db
        self._refreshing = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        # a toolbar (not a row of buttons) so narrow side-by-side panes get a » overflow menu
        bar = QToolBar()
        bar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        bar.addWidget(QLabel(t("browse.table") + " "))
        self.table_combo = QComboBox()
        self.table_combo.setMinimumWidth(150)
        self.table_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.table_combo.currentIndexChanged.connect(self._on_table_changed)
        bar.addWidget(self.table_combo)
        bar.addSeparator()
        self.refresh_button = bar.addAction(t("browse.refresh"), self.reload)
        self.refresh_button.setToolTip(t("browse.refresh") + " (F5)")
        self.clear_filters_button = bar.addAction(t("browse.clear_filters"),
                                                  self._on_clear_filters_clicked)
        self.insert_button = bar.addAction(t("browse.insert"), self._on_insert_clicked)
        self.delete_button = bar.addAction(t("browse.delete"), self._on_delete_clicked)
        self.format_button = bar.addAction(t("cf.button"), self.edit_format_rules)
        self.format_button.setToolTip(t("cf.tip"))
        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        bar.addWidget(spacer)
        self.count_label = QLabel()
        bar.addWidget(self.count_label)
        if closable:
            close_action = bar.addAction("✕", self.close_requested.emit)
            close_action.setToolTip(t("browse.close_pane"))
        self.toolbar = bar
        layout.addWidget(bar)

        prefs = preferences.current()
        self.model = SqliteTableModel(db, self, prefs.chunk_size, prefs.null_text)
        self.model.error_occurred.connect(self._on_model_error)
        self.model.total_changed.connect(self._on_total_changed)
        self.model.dataChanged.connect(lambda *_: self._emit_current_cell())
        self.view = QTableView()
        self.header = FilterHeader(self.view)
        self.view.setHorizontalHeader(self.header)
        self.view.setModel(self.model)
        self.header.sort_requested.connect(self._on_sort_requested)
        self.header.sectionPressed.disconnect()  # a title click sorts, it selects no column
        self.header.sectionEntered.disconnect()
        self.view.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectItems)
        self.view.verticalHeader().setDefaultSectionSize(24)
        self.view.selectionModel().currentChanged.connect(self._on_current_changed)
        self.header.filters_changed.connect(self._on_filters_changed)
        layout.addWidget(self.view)
        install_copy_menu(self.view, lambda: self.current_table() or "table",
                          self._extend_context_menu)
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
        self._refreshing = True  # do not replace messages such as "Table created"
        try:
            self._refresh_tables()
        finally:
            self._refreshing = False

    def _refresh_tables(self) -> None:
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
        if current in names:  # still blocked: a change signal would drop filters and sort
            self.table_combo.setCurrentIndex(names.index(current))
        self.table_combo.blockSignals(False)
        if current in names:
            self._show_table(current, keep_filters=True)
        elif names:
            self.table_combo.setCurrentIndex(0)
            self._show_table(names[0])
        else:
            self._show_table(None)

    def select_table(self, name: str) -> None:
        """Switch to ``name`` (e.g. from the Structure tab)."""
        index = self.table_combo.findText(name)
        if index < 0:  # created a moment ago: the debounced schema refresh has not run yet
            self.refresh_tables()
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
        self.model.set_format_rules(self.load_format_rules(name) if name else [])
        self.header.set_filter_count(len(self.model.columns))
        if keep_filters and (old_filters or old_sort):
            valid = set(self.model.columns)
            self.model.query.filters = {k: v for k, v in old_filters.items() if k in valid}
            self.model.query.sort = [s for s in old_sort if s[0] in valid]
            self.model.reload()
            for i, col in enumerate(self.model.columns):
                if col in self.model.query.filters:
                    self.header.set_filter_text(i, self.model.query.filters[col])
        self._show_sort()
        self._fit_columns()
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
                self.model.value(index.row(), index.column()),
                self.model.is_editable(index.column())
            )
        else:
            self.cell_cleared.emit()

    # ------------------------------------------------------------------ sorting
    def _on_sort_requested(self, section: int, extend: bool) -> None:
        if self.model.query is None or section >= len(self.model.columns):
            return
        column = self.model.columns[section]
        self.model.set_sort(browse.next_sort(self.model.query.sort, column, extend))
        self._show_sort()

    def _show_sort(self) -> None:
        """One sorted column: Qt's arrow. Several: numbered arrows in the titles."""
        sort = self.model.query.sort if self.model.query else []
        section, order = -1, Qt.SortOrder.AscendingOrder
        if len(sort) == 1:
            section = self.model.columns.index(sort[0][0])
            if sort[0][1] == "DESC":
                order = Qt.SortOrder.DescendingOrder
        self.header.setSortIndicatorShown(section >= 0)
        self.header.setSortIndicator(section, order)
        for column, _order in sort:  # make room for the arrow
            index = self.model.columns.index(column)
            needed = self.header.sectionSizeHint(index)
            if self.view.columnWidth(index) < needed:
                self.view.setColumnWidth(index, needed)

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
        if self.model.table and not self._refreshing:
            self.status_message.emit(t("browse.rows", n=total))

    def _on_model_error(self, message: str) -> None:
        QMessageBox.critical(self, t("app.error"), message)

    def _copy_selection(self) -> None:
        copy_as_tsv(self.view)

    def _extend_context_menu(self, menu) -> None:
        menu.addSeparator()
        menu.addAction(t("cf.button"), self.edit_format_rules)
        if self.model.editable:
            menu.addAction(t("act.fake_data"),
                           lambda: self.fake_data_requested.emit(self.current_table()))

    def _fit_columns(self) -> None:
        self.view.resizeColumnsToContents()
        for col in range(self.model.columnCount()):
            if self.view.columnWidth(col) > 300:
                self.view.setColumnWidth(col, 300)

    # ------------------------------------------------------------------ conditional formatting
    def _format_key(self) -> str | None:
        if self._db.path is None:
            return None
        digest = hashlib.sha1(str(self._db.path).lower().encode("utf-8")).hexdigest()[:16]
        return f"condFormats/{digest}"

    def _all_format_rules(self) -> dict[str, str]:
        key = self._format_key()
        try:
            data = json.loads(str(settings().value(key, "{}"))) if key else {}
        except ValueError:
            data = {}
        return data if isinstance(data, dict) else {}

    def load_format_rules(self, table: str) -> list[FormatRule]:
        """Saved conditional formatting rules of ``table`` in this database."""
        return rules_from_json(self._all_format_rules().get(table))

    def set_format_rules(self, rules: list[FormatRule]) -> None:
        """Apply and remember the rules of the current table."""
        table = self.current_table()
        if not table:
            return
        self.model.set_format_rules(rules)
        self._fit_columns()
        key = self._format_key()
        if key:
            data = self._all_format_rules()
            data[table] = rules_to_json(rules)
            settings().setValue(key, json.dumps(data, ensure_ascii=False))
        self.status_message.emit(t("cf.applied", n=len(rules)))

    def edit_format_rules(self) -> None:
        """Browse > Conditional formatting… button."""
        table = self.current_table()
        if not table:
            return
        dialog = CondFormatDialog(table, self.model.columns, self.model.format_rules, self)
        if dialog.exec() == CondFormatDialog.DialogCode.Accepted:
            self.set_format_rules(dialog.rules())

    def select_cell(self, row: int, column: int) -> None:
        """Programmatically select a cell (used by tests / smoke test)."""
        index = self.model.index(row, column)
        self.view.selectionModel().setCurrentIndex(
            index, QItemSelectionModel.SelectionFlag.ClearAndSelect
        )
