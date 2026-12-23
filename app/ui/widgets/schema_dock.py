"""DB Schema dock: read-only tree of tables/views and their columns."""

from __future__ import annotations

import sqlite3

from PySide6.QtWidgets import QDockWidget, QTreeWidget, QTreeWidgetItem, QWidget

from app.core import schema
from app.core.database import DatabaseManager
from app.ui.i18n import t


class SchemaDock(QDockWidget):
    """Compact schema overview (refreshed on ``schema_changed``)."""

    def __init__(self, db: DatabaseManager, parent: QWidget | None = None) -> None:
        super().__init__(t("dock.schema"), parent)
        self.setObjectName("SchemaDock")
        self._db = db
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels([t("col.name"), t("col.type")])
        self.tree.setColumnWidth(0, 180)
        self.setWidget(self.tree)

    def refresh(self) -> None:
        """Rebuild the tree from the database."""
        self.tree.clear()
        if not self._db.is_open:
            return
        try:
            objects = schema.list_objects(self._db)
            groups = {
                "table": QTreeWidgetItem([t("struct.tables"), ""]),
                "view": QTreeWidgetItem([t("struct.views"), ""]),
                "index": QTreeWidgetItem([t("struct.indexes"), ""]),
                "trigger": QTreeWidgetItem([t("struct.triggers"), ""]),
            }
            for obj in objects:
                item = QTreeWidgetItem([obj.name, ""])
                if obj.type in ("table", "view"):
                    for col in schema.get_columns(self._db, obj.name):
                        flag = " 🔑" if col.pk else ""
                        item.addChild(QTreeWidgetItem([col.name + flag, col.type]))
                else:
                    item.setText(1, obj.tbl_name)
                groups[obj.type].addChild(item)
        except sqlite3.Error:
            return
        for key, group in groups.items():
            group.setText(0, f"{group.text(0)} ({group.childCount()})")
            self.tree.addTopLevelItem(group)
            group.setExpanded(key == "table")
