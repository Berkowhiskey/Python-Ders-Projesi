"""Database Structure tab: tree of tables, views, indexes and triggers."""

from __future__ import annotations

import sqlite3

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QAction, QGuiApplication
from PySide6.QtWidgets import (
    QHBoxLayout,
    QMenu,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.core import schema
from app.core.database import DatabaseManager
from app.ui.i18n import t

ROLE_TYPE = Qt.ItemDataRole.UserRole
ROLE_NAME = Qt.ItemDataRole.UserRole + 1


class StructureTab(QWidget):
    """Shows the schema and offers create/modify/delete actions."""

    browse_requested = Signal(str)
    modify_requested = Signal(str)
    delete_requested = Signal(str, str)  # type, name
    create_table_requested = Signal()
    create_index_requested = Signal(str)  # table name ('' = none selected)
    create_view_requested = Signal()
    create_trigger_requested = Signal(str)  # table or view name ('' = none selected)

    def __init__(self, db: DatabaseManager, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._db = db
        layout = QVBoxLayout(self)
        bar = QHBoxLayout()
        self.create_table_button = QPushButton(t("struct.create_table"))
        self.create_index_button = QPushButton(t("struct.create_index"))
        self.create_view_button = QPushButton(t("act.create_view"))
        self.create_trigger_button = QPushButton(t("act.create_trigger"))
        self.modify_button = QPushButton(t("struct.modify_table"))
        self.delete_button = QPushButton(t("struct.delete"))
        self.create_table_button.clicked.connect(self.create_table_requested)
        self.create_index_button.clicked.connect(
            lambda: self.create_index_requested.emit(self._selected_table() or "")
        )
        self.create_view_button.clicked.connect(lambda: self.create_view_requested.emit())
        self.create_trigger_button.clicked.connect(
            lambda: self.create_trigger_requested.emit(self._selected_relation() or "")
        )
        self.modify_button.clicked.connect(self._on_modify_clicked)
        self.delete_button.clicked.connect(self._on_delete_clicked)
        for button in (self.create_table_button, self.create_index_button,
                       self.create_view_button, self.create_trigger_button, self.modify_button,
                       self.delete_button):
            bar.addWidget(button)
        bar.addStretch()
        layout.addLayout(bar)

        self.tree = QTreeWidget()
        self.tree.setHeaderLabels([t("col.name"), t("col.type"), t("col.schema")])
        self.tree.setColumnWidth(0, 260)
        self.tree.setColumnWidth(1, 140)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._on_context_menu)
        self.tree.itemDoubleClicked.connect(self._on_item_double_clicked)
        self.tree.currentItemChanged.connect(lambda *_: self._update_buttons())
        layout.addWidget(self.tree)
        self._update_buttons()

    # ------------------------------------------------------------------ refresh
    def refresh(self) -> None:
        """Rebuild the tree, keeping expanded groups and the selection when possible."""
        selected = self.selected_object()
        expanded = {
            self.tree.topLevelItem(i).data(0, ROLE_TYPE)
            for i in range(self.tree.topLevelItemCount())
            if self.tree.topLevelItem(i).isExpanded()
        } or {"table"}
        self.tree.clear()
        if not self._db.is_open:
            self._update_buttons()
            return
        try:
            objects = schema.list_objects(self._db)
        except sqlite3.Error:
            return
        labels = {"table": "struct.tables", "view": "struct.views",
                  "index": "struct.indexes", "trigger": "struct.triggers"}
        for obj_type, label in labels.items():
            members = [o for o in objects if o.type == obj_type]
            group = QTreeWidgetItem([f"{t(label)} ({len(members)})", "", ""])
            group.setData(0, ROLE_TYPE, obj_type)
            font = group.font(0)
            font.setBold(True)
            group.setFont(0, font)
            self.tree.addTopLevelItem(group)
            for obj in members:
                item = QTreeWidgetItem([obj.name, "", _one_line(obj.sql)])
                item.setData(0, ROLE_TYPE, obj.type)
                item.setData(0, ROLE_NAME, obj.name)
                item.setToolTip(2, obj.sql or "")
                if obj.type in ("index", "trigger"):
                    item.setText(1, obj.tbl_name)
                if obj.type in ("table", "view"):
                    self._add_columns(item, obj.name)
                group.addChild(item)
                if selected == (obj.type, obj.name):
                    self.tree.setCurrentItem(item)
            group.setExpanded(obj_type in expanded)
        self._update_buttons()

    def _add_columns(self, item: QTreeWidgetItem, table: str) -> None:
        try:
            columns = schema.get_columns(self._db, table)
        except sqlite3.Error:
            return
        for col in columns:
            parts = [f'"{col.name}"', col.type]
            if col.pk:
                parts.append("PRIMARY KEY")
            if col.notnull:
                parts.append("NOT NULL")
            if col.default is not None:
                parts.append(f"DEFAULT {col.default}")
            child = QTreeWidgetItem([col.name, col.type, " ".join(p for p in parts if p)])
            child.setData(0, ROLE_TYPE, "column")
            child.setData(0, ROLE_NAME, table)
            item.addChild(child)

    # ------------------------------------------------------------------ selection
    def selected_object(self) -> tuple[str, str] | None:
        """``(type, name)`` of the selected schema object (columns map to their table)."""
        item = self.tree.currentItem()
        if item is None or item.data(0, ROLE_NAME) is None:
            return None
        obj_type = item.data(0, ROLE_TYPE)
        if obj_type == "column":
            return ("table", item.data(0, ROLE_NAME)) if item.parent() and \
                item.parent().data(0, ROLE_TYPE) == "table" else None
        return obj_type, item.data(0, ROLE_NAME)

    def _selected_table(self) -> str | None:
        selected = self.selected_object()
        return selected[1] if selected and selected[0] == "table" else None

    def _selected_relation(self) -> str | None:
        selected = self.selected_object()
        return selected[1] if selected and selected[0] in ("table", "view") else None

    def _update_buttons(self) -> None:
        is_open = self._db.is_open
        selected = self.selected_object() if is_open else None
        self.create_table_button.setEnabled(is_open)
        self.create_index_button.setEnabled(is_open)
        self.create_view_button.setEnabled(is_open)
        self.create_trigger_button.setEnabled(is_open)
        self.modify_button.setEnabled(bool(selected and selected[0] == "table"))
        self.delete_button.setEnabled(selected is not None)

    def _on_modify_clicked(self) -> None:
        table = self._selected_table()
        if table:
            self.modify_requested.emit(table)

    def _on_delete_clicked(self) -> None:
        selected = self.selected_object()
        if selected:
            self.delete_requested.emit(*selected)

    def _on_item_double_clicked(self, item: QTreeWidgetItem, _column: int) -> None:
        if item.data(0, ROLE_TYPE) in ("table", "view") and item.data(0, ROLE_NAME):
            self.browse_requested.emit(item.data(0, ROLE_NAME))

    def _on_context_menu(self, pos: QPoint) -> None:
        item = self.tree.itemAt(pos)
        if item is not None:
            self.tree.setCurrentItem(item)
        selected = self.selected_object()
        menu = QMenu(self)
        if selected:
            obj_type, name = selected
            if obj_type in ("table", "view"):
                menu.addAction(t("struct.browse"), lambda: self.browse_requested.emit(name))
            if obj_type == "table":
                menu.addAction(t("struct.modify_table"), lambda: self.modify_requested.emit(name))
                menu.addAction(t("struct.create_index"),
                               lambda: self.create_index_requested.emit(name))
            if obj_type in ("table", "view"):
                menu.addAction(t("act.create_trigger"),
                               lambda: self.create_trigger_requested.emit(name))
            delete = QAction(t("struct.delete_object", type=t(f"type.{obj_type}")), menu)
            delete.triggered.connect(lambda: self.delete_requested.emit(obj_type, name))
            menu.addAction(delete)
            menu.addSeparator()
            menu.addAction(t("struct.copy_create"), lambda: self._copy_create(name))
            menu.addSeparator()
        menu.addAction(t("struct.create_table"), self.create_table_requested.emit)
        menu.addAction(t("act.create_view"), self.create_view_requested.emit)
        menu.exec(self.tree.viewport().mapToGlobal(pos))

    def _copy_create(self, name: str) -> None:
        sql = schema.get_create_sql(self._db, name) or ""
        QGuiApplication.clipboard().setText(sql + ";")


def _one_line(sql: str | None) -> str:
    return " ".join((sql or "").split())
