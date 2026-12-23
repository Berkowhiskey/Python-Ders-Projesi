"""Read-only in-memory model for Execute SQL results."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt

from app.ui.models.cell_format import cell_role_data, is_image, thumbnail


class QueryResultModel(QAbstractTableModel):
    """Holds the rows of one query result (already capped by the core)."""

    def __init__(self, parent=None, null_text: str = "NULL") -> None:
        super().__init__(parent)
        self.null_text = null_text
        self._columns: list[str] = []
        self._rows: list[tuple] = []

    @property
    def columns(self) -> list[str]:
        """Column names."""
        return list(self._columns)

    @property
    def rows(self) -> list[tuple]:
        """All rows."""
        return self._rows

    def set_result(self, columns: list[str], rows: list[tuple]) -> None:
        """Replace the shown result."""
        self.beginResetModel()
        self._columns = list(columns)
        self._rows = list(rows)
        self.endResetModel()

    def clear(self) -> None:
        """Show nothing."""
        self.set_result([], [])

    def value(self, row: int, column: int) -> Any:
        """Raw cell value."""
        return self._rows[row][column]

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(self._rows)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(self._columns)

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        if not index.isValid():
            return None
        value = self._rows[index.row()][index.column()]
        if role == Qt.ItemDataRole.DecorationRole:
            return thumbnail(value) if is_image(value) else None
        return cell_role_data(value, role, self.null_text)

    def headerData(self, section: int, orientation: Qt.Orientation,  # noqa: N802
                   role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        if orientation == Qt.Orientation.Horizontal:
            return self._columns[section] if section < len(self._columns) else None
        return str(section + 1)
