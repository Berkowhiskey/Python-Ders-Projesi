"""Copy grid selections as text, INSERT statements or a Markdown table (context menu)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QMenu, QTableView

from app.core.formats import insert_statements, to_markdown
from app.ui.i18n import t


def selection_data(view: QTableView) -> tuple[list[str], list[list[Any]]]:
    """Columns and rows covered by the selection (bounding rows x selected columns).

    The model must offer ``columns`` and ``value(row, column)`` returning the raw cell value.
    """
    indexes = view.selectionModel().selectedIndexes() if view.selectionModel() else []
    if not indexes:
        return [], []
    model = view.model()
    rows = sorted({i.row() for i in indexes})
    columns = sorted({i.column() for i in indexes})
    names = [model.columns[c] for c in columns]  # header texts may carry sort marks
    return names, [[model.value(r, c) for c in columns] for r in rows]


def copy_as_tsv(view: QTableView) -> None:
    """Tab-separated text of the selected cells (BLOBs as <BLOB>)."""
    _columns, rows = selection_data(view)
    if rows:
        def text(value: Any) -> str:
            if value is None:
                return ""
            if isinstance(value, (bytes, bytearray, memoryview)):
                return "<BLOB>"
            return str(value)
        QGuiApplication.clipboard().setText("\n".join("\t".join(text(v) for v in r)
                                                      for r in rows))


def copy_as_insert(view: QTableView, table: str) -> None:
    """INSERT statements for the selected rows/columns."""
    columns, rows = selection_data(view)
    if rows:
        QGuiApplication.clipboard().setText(insert_statements(table, columns, rows))


def copy_as_markdown(view: QTableView) -> None:
    """Markdown table of the selection."""
    columns, rows = selection_data(view)
    if rows:
        QGuiApplication.clipboard().setText(to_markdown(columns, rows))


def install_copy_menu(view: QTableView, table_name: Callable[[], str],
                      extra: Callable[[QMenu], None] | None = None) -> None:
    """Right-click menu on a grid: Copy, Copy as INSERT, Copy as Markdown."""
    view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)

    def show_menu(pos) -> None:
        menu = QMenu(view)
        has_selection = bool(view.selectionModel() and view.selectionModel().hasSelection())
        for label, slot in ((t("grid.copy") + "\tCtrl+C", lambda: copy_as_tsv(view)),
                            (t("grid.copy_insert"), lambda: copy_as_insert(view, table_name())),
                            (t("grid.copy_markdown"), lambda: copy_as_markdown(view))):
            action = menu.addAction(label, slot)
            action.setEnabled(has_selection)
        if extra is not None:
            extra(menu)
        menu.exec(view.viewport().mapToGlobal(pos))

    view.customContextMenuRequested.connect(show_menu)
