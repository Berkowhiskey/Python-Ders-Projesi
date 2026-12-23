"""Query History dock: searchable list of executed queries and saved favourites."""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDockWidget,
    QHBoxLayout,
    QInputDialog,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.core.history import HistoryEntry, QueryHistory
from app.ui.i18n import t

STAR = "★"


def _one_line(sql: str, limit: int = 160) -> str:
    text = " ".join(sql.split())
    return text if len(text) <= limit else text[:limit] + "…"


def _short_time(timestamp: str) -> str:
    try:
        moment = datetime.fromisoformat(timestamp)
    except ValueError:
        return timestamp
    if moment.date() == datetime.now().date():
        return moment.strftime("%H:%M:%S")
    return moment.strftime("%d.%m.%Y %H:%M")


class HistoryDock(QDockWidget):
    """Shows :class:`QueryHistory`; double-click sends the SQL to the editor."""

    sql_requested = Signal(str)

    def __init__(self, history: QueryHistory, parent: QWidget | None = None) -> None:
        super().__init__(t("dock.history"), parent)
        self.setObjectName("HistoryDock")
        self.history = history
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(4, 4, 4, 4)
        top = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText(t("history.search"))
        self.search.setClearButtonEnabled(True)
        self.scope = QComboBox()
        self.scope.addItem(t("history.all"), "all")
        self.scope.addItem(f"{STAR} {t('history.favorites')}", "favorites")
        top.addWidget(self.search, 1)
        top.addWidget(self.scope)
        layout.addLayout(top)

        self.tree = QTreeWidget()
        self.tree.setHeaderLabels([STAR, t("history.time"), "SQL"])
        self.tree.setRootIsDecorated(False)
        self.tree.setAlternatingRowColors(True)
        self.tree.setColumnWidth(0, 28)
        self.tree.setColumnWidth(1, 120)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        layout.addWidget(self.tree)

        buttons = QHBoxLayout()
        self.use_button = QPushButton(t("history.use"))
        self.favorite_button = QPushButton(f"{STAR} {t('history.favorite')}")
        self.delete_button = QPushButton(t("history.delete"))
        self.clear_button = QPushButton(t("history.clear"))
        for button in (self.use_button, self.favorite_button, self.delete_button):
            buttons.addWidget(button)
        buttons.addStretch()
        buttons.addWidget(self.clear_button)
        layout.addLayout(buttons)
        self.setWidget(body)

        self.search.textChanged.connect(self.refresh)
        self.scope.currentIndexChanged.connect(self.refresh)
        self.tree.itemDoubleClicked.connect(lambda *_: self._on_use_clicked())
        self.tree.currentItemChanged.connect(lambda *_: self._update_buttons())
        self.tree.customContextMenuRequested.connect(self._on_context_menu)
        self.use_button.clicked.connect(self._on_use_clicked)
        self.favorite_button.clicked.connect(self._on_favorite_clicked)
        self.delete_button.clicked.connect(self._on_delete_clicked)
        self.clear_button.clicked.connect(self._on_clear_clicked)
        self.refresh()

    # ------------------------------------------------------------------ content
    def refresh(self) -> None:
        """Re-fill the list from the history (search text and scope applied)."""
        text = self.search.text().strip()
        entries = self.history.search(text) if text else list(self.history.entries)
        if self.scope.currentData() == "favorites":
            entries = [e for e in entries if e.favorite]
        self.tree.clear()
        for entry in entries:
            label = f"[{entry.title}] " if entry.title else ""
            item = QTreeWidgetItem([STAR if entry.favorite else "", _short_time(entry.timestamp),
                                    label + _one_line(entry.sql)])
            tip = entry.sql if len(entry.sql) < 3000 else entry.sql[:3000] + "…"
            item.setToolTip(2, f"{entry.database}\n\n{tip}" if entry.database else tip)
            item.setData(0, Qt.ItemDataRole.UserRole, entry)
            self.tree.addTopLevelItem(item)
        self._update_buttons()

    def add_query(self, sql: str, database: str = "") -> None:
        """Record an executed query."""
        if self.history.add(sql, database) is not None:
            self.refresh()

    def add_favorite(self, sql: str, title: str, database: str = "") -> None:
        """Save a snippet as a favourite."""
        if self.history.add_favorite(sql, title, database) is not None:
            self.refresh()

    def current_entry(self) -> HistoryEntry | None:
        """The selected entry."""
        item = self.tree.currentItem()
        return item.data(0, Qt.ItemDataRole.UserRole) if item else None

    def _update_buttons(self) -> None:
        has = self.current_entry() is not None
        for button in (self.use_button, self.favorite_button, self.delete_button):
            button.setEnabled(has)
        self.clear_button.setEnabled(bool(self.history.entries))

    # ------------------------------------------------------------------ actions
    def _on_use_clicked(self) -> None:
        entry = self.current_entry()
        if entry is not None:
            self.sql_requested.emit(entry.sql)

    def _on_favorite_clicked(self) -> None:
        entry = self.current_entry()
        if entry is None:
            return
        if entry.favorite:
            self.history.set_favorite(entry, False)
        else:
            title, ok = QInputDialog.getText(self, t("history.favorite"),
                                             t("history.favorite_title"),
                                             text=entry.title or _one_line(entry.sql, 40))
            if not ok:
                return
            self.history.set_favorite(entry, True, title)
        self.refresh()

    def _on_delete_clicked(self) -> None:
        entry = self.current_entry()
        if entry is not None:
            self.history.remove(entry)
            self.refresh()

    def _on_clear_clicked(self) -> None:
        answer = QMessageBox.question(self, t("history.clear"), t("history.confirm_clear"))
        if answer == QMessageBox.StandardButton.Yes:
            self.history.clear(keep_favorites=True)
            self.refresh()

    def _on_context_menu(self, pos) -> None:
        entry = self.current_entry()
        if entry is None:
            return
        menu = QMenu(self)
        menu.addAction(t("history.use"), self._on_use_clicked)
        menu.addAction(t("history.copy"),
                       lambda: QApplication.clipboard().setText(entry.sql))
        menu.addAction(f"{STAR} {t('history.favorite')}", self._on_favorite_clicked)
        menu.addSeparator()
        menu.addAction(t("history.delete"), self._on_delete_clicked)
        menu.exec(self.tree.viewport().mapToGlobal(pos))
