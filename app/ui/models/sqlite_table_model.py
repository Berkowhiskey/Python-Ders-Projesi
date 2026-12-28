"""Lazy-loading table model for the Browse Data tab."""

from __future__ import annotations

import sqlite3
from typing import Any

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont

from app.core import browse, schema
from app.core.browse import ROWID_ALIAS, BrowseQuery
from app.core.cond_format import FormatRule, first_match
from app.core.database import DatabaseManager
from app.ui.i18n import t
from app.ui.models.cell_format import cell_role_data, is_blob, is_image, thumbnail

DEFAULT_CHUNK = 1000
_FORMAT_ROLES = (Qt.ItemDataRole.BackgroundRole, Qt.ItemDataRole.ForegroundRole,
                 Qt.ItemDataRole.FontRole)


def _rule_role_data(rule: FormatRule, role: int):
    if role == Qt.ItemDataRole.BackgroundRole:
        return QBrush(QColor(rule.background))
    if role == Qt.ItemDataRole.ForegroundRole:
        # readable text on the rule colour, unless the rule sets its own text colour
        if rule.foreground:
            return QBrush(QColor(rule.foreground))
        dark = QColor(rule.background).lightness() > 128
        return QBrush(QColor("#000000" if dark else "#ffffff"))
    if role == Qt.ItemDataRole.FontRole and rule.bold:
        font = QFont()
        font.setBold(True)
        return font
    return None


class SqliteTableModel(QAbstractTableModel):
    """Shows a table/view page by page (``canFetchMore``/``fetchMore``).

    Filtering and sorting happen in SQL (WHERE / ORDER BY). Rows are identified by
    rowid, or by primary key for WITHOUT ROWID tables; views are read-only.
    """

    error_occurred = Signal(str)
    total_changed = Signal(int)

    def __init__(self, db: DatabaseManager, parent=None, chunk_size: int = DEFAULT_CHUNK,
                 null_text: str = "NULL") -> None:
        super().__init__(parent)
        self._db = db
        self._chunk = chunk_size
        self.null_text = null_text
        self._query: BrowseQuery | None = None
        self._columns: list[str] = []
        self._generated: set[int] = set()  # generated columns are read-only
        self._rows: list[list[Any]] = []
        self._total = 0
        self._offset = 0  # 1 if the first fetched column is the rowid
        self.editable = False
        self.format_rules: list[FormatRule] = []

    # ------------------------------------------------------------------ setup
    @property
    def table(self) -> str | None:
        """Name of the shown table/view."""
        return self._query.table if self._query else None

    @property
    def columns(self) -> list[str]:
        """Visible column names."""
        return list(self._columns)

    @property
    def total_rows(self) -> int:
        """Rows matching the current filter (not only loaded ones)."""
        return self._total

    @property
    def query(self) -> BrowseQuery | None:
        """The current browse query."""
        return self._query

    def set_table(self, table: str | None) -> None:
        """Show another table (filters and sort are reset)."""
        if not table or not self._db.is_open:
            self._query = None
            self._columns = []
            self.editable = False
        else:
            self._query = browse.make_browse_query(self._db, table)
            columns = schema.get_columns(self._db, table)
            self._columns = [c.name for c in columns]
            self._generated = {i for i, c in enumerate(columns) if c.generated}
            self._offset = 1 if self._query.with_rowid else 0
            self.editable = schema.object_type(self._db, table) == "table" and bool(
                self._query.with_rowid or self._query.key_columns)
        self.reload()

    def set_filters(self, filters: dict[str, str]) -> None:
        """Apply column filters (column name -> expression)."""
        if self._query is not None:
            self._query.filters = {k: v for k, v in filters.items() if v.strip()}
            self.reload()

    def set_sort(self, sort: list[tuple[str, str]]) -> None:
        """Apply ORDER BY columns."""
        if self._query is not None:
            self._query.sort = sort
            self.reload()

    def reload(self) -> None:
        """Re-count and reload the first chunk."""
        self.beginResetModel()
        self._rows = []
        self._total = 0
        if self._query is not None:
            try:
                self._total = browse.count_rows(self._db, self._query)
                self._load_chunk()
            except sqlite3.Error as exc:
                self.error_occurred.emit(str(exc))
        self.endResetModel()
        self.total_changed.emit(self._total)

    def _load_chunk(self) -> int:
        _cols, rows = browse.fetch_page(self._db, self._query, len(self._rows), self._chunk)
        self._rows.extend(list(r) for r in rows)
        return len(rows)

    # ------------------------------------------------------------------ lazy loading
    def canFetchMore(self, parent: QModelIndex = QModelIndex()) -> bool:  # noqa: N802
        return not parent.isValid() and self._query is not None and len(self._rows) < self._total

    def fetchMore(self, parent: QModelIndex = QModelIndex()) -> None:  # noqa: N802
        if parent.isValid() or self._query is None:
            return
        try:
            _cols, rows = browse.fetch_page(self._db, self._query, len(self._rows), self._chunk)
        except sqlite3.Error as exc:
            self.error_occurred.emit(str(exc))
            return
        if not rows:
            self._total = len(self._rows)
            return
        start = len(self._rows)
        self.beginInsertRows(QModelIndex(), start, start + len(rows) - 1)
        self._rows.extend(list(r) for r in rows)
        self.endInsertRows()

    def fetch_all_until(self, row_count: int) -> None:
        """Load chunks until at least ``row_count`` rows are loaded (or all)."""
        while len(self._rows) < row_count and self.canFetchMore():
            self.fetchMore()

    # ------------------------------------------------------------------ Qt model API
    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(self._rows)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(self._columns)

    def value(self, row: int, column: int) -> Any:
        """Raw value of a cell."""
        return self._rows[row][column + self._offset]

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        if not index.isValid():
            return None
        value = self.value(index.row(), index.column())
        if role == Qt.ItemDataRole.EditRole:
            return "" if value is None else str(value)
        if role == Qt.ItemDataRole.DecorationRole:
            return thumbnail(value) if is_image(value) else None
        if self.format_rules and role in _FORMAT_ROLES:
            rule = first_match(self.format_rules, self._columns[index.column()], value)
            if rule is not None:
                styled = _rule_role_data(rule, role)
                if styled is not None:
                    return styled
        return cell_role_data(value, role, self.null_text)

    def set_display_options(self, chunk_size: int, null_text: str) -> None:
        """Apply Preferences: lazy-load chunk size and NULL text."""
        self._chunk = max(1, chunk_size)
        self.null_text = null_text
        if self._rows:
            self.dataChanged.emit(self.index(0, 0),
                                  self.index(len(self._rows) - 1, len(self._columns) - 1))

    def set_format_rules(self, rules: list[FormatRule]) -> None:
        """Conditional formatting rules (display only; F28)."""
        self.format_rules = list(rules)
        if self._rows:
            self.dataChanged.emit(self.index(0, 0),
                                  self.index(len(self._rows) - 1, len(self._columns) - 1))

    def headerData(self, section: int, orientation: Qt.Orientation,  # noqa: N802
                   role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.ToolTipRole:
            return t("browse.sort_tip")
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        if orientation == Qt.Orientation.Horizontal:
            if section >= len(self._columns):
                return None
            return self._columns[section] + self._sort_mark(self._columns[section])
        return str(section + 1)

    def _sort_mark(self, column: str) -> str:
        """' ▲1', ' ▼2'... when several columns are sorted (one column uses Qt's arrow)."""
        sort = self._query.sort if self._query else []
        if len(sort) < 2:
            return ""
        for number, (name, order) in enumerate(sort, start=1):
            if name == column:
                return f" {'▼' if order == 'DESC' else '▲'}{number}"
        return ""

    def flags(self, index: QModelIndex) -> Qt.ItemFlag:
        base = super().flags(index)
        if index.isValid() and self.is_editable(index.column()) and not is_blob(
            self.value(index.row(), index.column())
        ):
            base |= Qt.ItemFlag.ItemIsEditable
        return base

    def sort(self, column: int, order: Qt.SortOrder = Qt.SortOrder.AscendingOrder) -> None:
        if self._query is None or not 0 <= column < len(self._columns):
            return
        direction = "DESC" if order == Qt.SortOrder.DescendingOrder else "ASC"
        self.set_sort([(self._columns[column], direction)])

    def setData(self, index: QModelIndex, value: Any,  # noqa: N802
                role: int = Qt.ItemDataRole.EditRole) -> bool:
        if role != Qt.ItemDataRole.EditRole or not index.isValid():
            return False
        old = self.value(index.row(), index.column())
        if isinstance(value, str):
            if old is None and value == "":
                return False
            value = _convert_like(old, value)
        if value == old and type(value) is type(old):
            return False
        return self.set_cell_value(index.row(), index.column(), value)

    # ------------------------------------------------------------------ editing
    def is_editable(self, column: int) -> bool:
        """True if values of this column can be changed."""
        return self.editable and column not in self._generated

    def row_key(self, row: int) -> dict[str, Any]:
        """Identity of a loaded row: rowid or primary key values."""
        assert self._query is not None
        data = self._rows[row]
        if self._query.with_rowid:
            return {ROWID_ALIAS: data[0]}
        return {c: data[self._columns.index(c)] for c in self._query.key_columns}

    def set_cell_value(self, row: int, column: int, value: Any) -> bool:
        """Write a value (any type, including None and bytes) to the database."""
        if not self.is_editable(column) or self._query is None:
            return False
        try:
            key = self.row_key(row)
            browse.update_cell(self._db, self._query.table, key, self._columns[column], value,
                               self._query.rowid_name)
            if not self._query.with_rowid and self._columns[column] in key:
                key[self._columns[column]] = value
            fresh = browse.fetch_row(self._db, self._query.table, key, self._query.with_rowid,
                                     self._query.rowid_name)
        except sqlite3.Error as exc:
            self.error_occurred.emit(str(exc))
            return False
        if fresh is not None:
            self._rows[row] = list(fresh)
        left = self.index(row, 0)
        self.dataChanged.emit(left, self.index(row, len(self._columns) - 1))
        return True

    def insert_row(self) -> int | None:
        """Insert a default row; returns its model row index if visible."""
        if not self.editable or self._query is None:
            return None
        try:
            rowid = browse.insert_row(self._db, self._query.table)
        except sqlite3.Error as exc:
            self.error_occurred.emit(str(exc))
            return None
        self.reload()
        if not self._query.with_rowid:
            return None
        self.fetch_all_until(min(self._total, 100_000))
        for i, data in enumerate(self._rows):
            if data[0] == rowid:
                return i
        return None

    def delete_rows(self, rows: list[int]) -> int:
        """Delete the given model rows; returns the number of deleted rows."""
        if not self.editable or self._query is None or not rows:
            return 0
        try:
            keys = [self.row_key(r) for r in sorted(set(rows))]
            deleted = browse.delete_rows(self._db, self._query.table, keys,
                                         self._query.rowid_name)
        except sqlite3.Error as exc:
            self.error_occurred.emit(str(exc))
            return 0
        self.reload()
        return deleted


def _convert_like(old: Any, text: str) -> Any:
    """Keep numeric types when the user edits a numeric cell with numeric text."""
    if isinstance(old, bool) or not isinstance(old, (int, float)):
        return text
    try:
        return int(text)
    except ValueError:
        try:
            return float(text.replace(",", ".")) if text.count(",") <= 1 else text
        except ValueError:
            return text
