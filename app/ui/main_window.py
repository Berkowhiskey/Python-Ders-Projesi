"""Main window: menus, toolbar, tabs, docks, file handling and dirty-state tracking."""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QCloseEvent, QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QTabWidget,
)

from app import APP_NAME, __version__
from app.core import schema
from app.core.database import DatabaseManager
from app.core.history import QueryHistory, default_history_path
from app.ui.app_settings import settings
from app.ui.db_signals import DbSignals
from app.ui.i18n import load_language, t
from app.ui.format_actions import FormatActionsMixin
from app.ui.main_actions import DatabaseActionsMixin
from app.ui.main_menus import MenuMixin
from app.ui import theme
from app.ui.tabs.browse_tab import BrowseTab
from app.ui.tabs.er_tab import ErTab
from app.ui.tabs.pragmas_tab import PragmasTab
from app.ui.tabs.sql_tab import SqlTab
from app.ui.tabs.structure_tab import StructureTab
from app.ui.widgets.edit_cell_dock import EditCellDock
from app.ui.widgets.history_dock import HistoryDock
from app.ui.widgets.schema_dock import SchemaDock
from app.ui.widgets.sql_log_dock import SqlLogDock

log = logging.getLogger(__name__)
MAX_RECENT = 10
DB_SUFFIXES = {".db", ".sqlite", ".sqlite3", ".db3", ".s3db", ".sl3"}
TAB_STRUCTURE, TAB_BROWSE, TAB_PRAGMAS, TAB_SQL, TAB_ER = range(5)


class MainWindow(MenuMixin, FormatActionsMixin, DatabaseActionsMixin, QMainWindow):
    """The PyDB Browser main window."""

    def __init__(self) -> None:
        super().__init__()
        load_language(settings().value("language", "tr"))
        theme.apply_theme(settings().value("theme", "light"))
        self.db = DatabaseManager()
        self._busy = False
        self._schema_pending = False
        self.signals = DbSignals(self.db, self)
        self.setAcceptDrops(True)
        self.resize(1280, 820)

        self.tabs = QTabWidget()
        self.structure_tab = StructureTab(self.db)
        self.browse_tab = BrowseTab(self.db)
        self.pragmas_tab = PragmasTab(self.db)
        self.sql_tab = SqlTab(self.db)
        self.er_tab = ErTab(self.db)
        self.tabs.addTab(self.structure_tab, t("tab.structure"))
        self.tabs.addTab(self.browse_tab, t("tab.browse"))
        self.tabs.addTab(self.pragmas_tab, t("tab.pragmas"))
        self.tabs.addTab(self.sql_tab, t("tab.sql"))
        self.tabs.addTab(self.er_tab, t("tab.er"))
        self.setCentralWidget(self.tabs)

        self.edit_cell_dock = EditCellDock(self)
        self.schema_dock = SchemaDock(self.db, self)
        self.sql_log_dock = SqlLogDock(self)
        self.history_dock = HistoryDock(QueryHistory(default_history_path()), self)
        right = Qt.DockWidgetArea.RightDockWidgetArea
        self.addDockWidget(right, self.edit_cell_dock)
        self.addDockWidget(right, self.schema_dock)
        self.tabifyDockWidget(self.schema_dock, self.sql_log_dock)
        self.tabifyDockWidget(self.sql_log_dock, self.history_dock)
        self.schema_dock.raise_()

        self._create_actions()
        self._create_menus()
        self._create_toolbar()
        self._connect_signals()
        self.path_label = QLabel()
        self.statusBar().addPermanentWidget(self.path_label)
        self.statusBar().addPermanentWidget(QLabel(f"SQLite {self.db.sqlite_version()}"))
        state = settings().value("windowState")
        geometry = settings().value("geometry")
        if geometry is not None:
            self.restoreGeometry(geometry)
        if state is not None:
            self.restoreState(state)
        else:
            QTimer.singleShot(0, lambda: self.resizeDocks(
                [self.edit_cell_dock], [380], Qt.Orientation.Horizontal))
        self._refresh_schema()
        self._update_state()

    def _connect_signals(self) -> None:
        self.signals.log_entry.connect(self.sql_log_dock.add_entry)
        self.signals.schema_changed.connect(self._refresh_schema)
        self.signals.state_changed.connect(self._update_state)
        st = self.structure_tab
        st.browse_requested.connect(self.browse_table)
        st.modify_requested.connect(self.modify_table)
        st.delete_requested.connect(self.delete_object)
        st.create_table_requested.connect(self.create_table)
        st.create_index_requested.connect(self.create_index)
        self.browse_tab.current_cell_changed.connect(self.edit_cell_dock.set_value)
        self.browse_tab.cell_cleared.connect(self.edit_cell_dock.clear)
        self.browse_tab.status_message.connect(lambda m: self.statusBar().showMessage(m, 5000))
        self.edit_cell_dock.value_applied.connect(self.browse_tab.apply_cell_value)
        self.pragmas_tab.status_message.connect(lambda m: self.statusBar().showMessage(m, 5000))
        self.sql_tab.executed.connect(self._on_sql_executed)
        self.sql_tab.export_result_requested.connect(self.export_result)
        self.er_tab.browse_requested.connect(self.browse_table)
        self.sql_tab.query_run.connect(self._on_query_run)
        self.sql_tab.running_changed.connect(self._set_busy)
        self.sql_tab.favorite_requested.connect(self.save_favorite)
        self.history_dock.sql_requested.connect(self.open_sql_text)
        self.tabs.currentChanged.connect(self._on_tab_changed)
        self.er_tab.status_message.connect(lambda m: self.statusBar().showMessage(m, 5000))

    # ------------------------------------------------------------------ state
    def _refresh_schema(self) -> None:
        """Single entry point for every schema view (rule: one schema_changed signal)."""
        if self._busy:  # the worker thread holds the connection: refresh when it is done
            self._schema_pending = True
            return
        self.structure_tab.refresh()
        self.schema_dock.refresh()
        self.browse_tab.refresh_tables()
        self.pragmas_tab.refresh()
        self.er_tab.schema_changed()
        self._update_completion()

    def _update_completion(self) -> None:
        columns: dict[str, list[str]] = {}
        views: set[str] = set()
        if self.db.is_open:
            try:
                columns = {name: [c.name for c in cols]
                           for name, cols in schema.get_schema_map(self.db).items()}
                views = set(schema.list_views(self.db))
            except sqlite3.Error as exc:
                log.warning("completion schema not loaded: %s", exc)
        self.sql_tab.set_schema(columns, views)

    def _update_state(self) -> None:
        is_open = self.db.is_open
        dirty = self.db.in_transaction
        idle = not self._busy
        for action in self.db_actions:
            action.setEnabled(is_open and idle)
        for action in (self.new_action, self.open_action, self.import_sql_action,
                       self.er_action):
            action.setEnabled(idle)
        self.recent_menu.setEnabled(idle and bool(self.recent_files()))
        self.write_action.setEnabled(dirty and idle)
        self.revert_action.setEnabled(dirty and idle)
        name = self.db.path.name if self.db.path else ""
        title = f"{APP_NAME} - {name}" if is_open else APP_NAME
        self.setWindowTitle(title + (" *" if dirty else ""))
        self.path_label.setText(str(self.db.path) if self.db.path else t("status.no_db"))

    def _set_busy(self, busy: bool) -> None:
        """Lock everything that touches the database while a background query runs."""
        self._busy = busy
        sql_index = self.tabs.indexOf(self.sql_tab)
        for index in range(self.tabs.count()):
            if index != sql_index:
                self.tabs.setTabEnabled(index, not busy)
        self.edit_cell_dock.widget().setEnabled(not busy)
        self.setAcceptDrops(not busy)
        if busy:
            self.statusBar().showMessage(t("status.query_running"))
        else:
            self.statusBar().clearMessage()
            if self._schema_pending:
                self._schema_pending = False
                self._refresh_schema()
        self._update_state()

    def _on_query_run(self, sql: str) -> None:
        self.history_dock.add_query(sql, self.db.path.name if self.db.path else "")

    def open_sql_text(self, sql: str) -> None:
        """Show SQL (e.g. from the history) in the Execute SQL tab."""
        self.tabs.setCurrentWidget(self.sql_tab)
        self.sql_tab.open_text(sql)

    def save_favorite(self, sql: str) -> None:
        """Ask for a title and store the SQL as a favourite snippet."""
        first_line = " ".join(sql.split())[:40]
        title, ok = QInputDialog.getText(self, t("history.favorite"),
                                         t("history.favorite_title"), text=first_line)
        if ok:
            self.history_dock.add_favorite(sql, title,
                                           self.db.path.name if self.db.path else "")
            self.history_dock.show()
            self.history_dock.raise_()
            self.statusBar().showMessage(t("status.favorite_saved"), 4000)

    def _on_tab_changed(self, _index: int) -> None:
        if self.tabs.currentWidget() is self.er_tab:
            self.er_tab.ensure_built()

    def _on_sql_executed(self, result) -> None:
        if result.had_write and not result.had_ddl:
            self.browse_tab.reload()
        self._update_state()

    # ------------------------------------------------------------------ file handling
    def confirm_discard(self) -> bool:
        """Ask what to do with pending changes; True means it is OK to continue."""
        if not self.db.in_transaction:
            return True
        buttons = (QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard
                   | QMessageBox.StandardButton.Cancel)
        answer = QMessageBox.question(self, APP_NAME, t("msg.unsaved_changes"), buttons)
        if answer == QMessageBox.StandardButton.Save:
            return self.write_changes()
        if answer == QMessageBox.StandardButton.Discard:
            self.db.rollback()
            return True
        return False

    def new_database(self) -> None:
        """File > New Database."""
        if not self.confirm_discard():
            return
        path, _ = QFileDialog.getSaveFileName(self, t("act.new"), self._last_dir("new.db"),
                                              t("filter.db"))
        if not path:
            return
        try:
            self.db.create(path)
        except (sqlite3.Error, OSError) as exc:
            self.show_error(exc)
            return
        self._after_open(Path(path))
        self.create_table()

    def open_database_dialog(self) -> None:
        """File > Open Database."""
        path, _ = QFileDialog.getOpenFileName(self, t("act.open"), self._last_dir(),
                                              t("filter.db"))
        if path:
            self.open_database(path)

    def open_database(self, path: str | Path) -> bool:
        """Open a database file (asks about pending changes first)."""
        if not self.confirm_discard():
            return False
        try:
            self.db.open(path)
        except FileNotFoundError:
            QMessageBox.warning(self, APP_NAME, t("msg.file_not_found", path=path))
            self._remove_recent(str(path))
            return False
        except (sqlite3.Error, OSError) as exc:
            self.show_error(exc, t("msg.open_failed", path=path))
            return False
        self._after_open(Path(path))
        return True

    def _after_open(self, path: Path) -> None:
        self._add_recent(str(path.resolve()))
        settings().setValue("lastDir", str(path.resolve().parent))
        self.edit_cell_dock.clear()
        self.tabs.setCurrentIndex(TAB_STRUCTURE)
        self.statusBar().showMessage(t("status.opened", path=path), 5000)
        self._update_state()

    def close_database(self) -> bool:
        """File > Close Database."""
        if not self.db.is_open or not self.confirm_discard():
            return not self.db.is_open
        self.db.close()
        self.edit_cell_dock.clear()
        return True

    def write_changes(self) -> bool:
        """Commit pending changes (Ctrl+S)."""
        if not self.db.is_open:
            return True
        try:
            self.db.commit()
        except sqlite3.Error as exc:
            self.show_error(exc)
            return False
        self.statusBar().showMessage(t("status.written"), 4000)
        return True

    def revert_changes(self) -> None:
        """Roll back pending changes."""
        if not self.db.in_transaction:
            return
        answer = QMessageBox.question(self, APP_NAME, t("msg.confirm_revert"))
        if answer == QMessageBox.StandardButton.Yes:
            try:
                self.db.rollback()
            except sqlite3.Error as exc:
                self.show_error(exc)
            self.browse_tab.reload()
            self.statusBar().showMessage(t("status.reverted"), 4000)

    def _last_dir(self, filename: str = "") -> str:
        base = settings().value("lastDir", str(Path.home()))
        return str(Path(base) / filename) if filename else base

    # ------------------------------------------------------------------ recent files
    def recent_files(self) -> list[str]:
        """Most-recently opened database paths."""
        value = settings().value("recentFiles", [])
        if isinstance(value, str):
            value = [value]
        return [str(v) for v in (value or [])]

    def _add_recent(self, path: str) -> None:
        files = [p for p in self.recent_files() if p != path]
        settings().setValue("recentFiles", [path, *files][:MAX_RECENT])
        self._rebuild_recent_menu()

    def _remove_recent(self, path: str) -> None:
        settings().setValue("recentFiles", [p for p in self.recent_files() if p != path])
        self._rebuild_recent_menu()

    def _rebuild_recent_menu(self) -> None:
        self.recent_menu.clear()
        files = self.recent_files()
        for i, path in enumerate(files, start=1):
            action = self.recent_menu.addAction(f"&{i % 10}  {path}")
            action.triggered.connect(lambda _checked=False, p=path: self.open_database(p))
        if files:
            self.recent_menu.addSeparator()
            self.recent_menu.addAction(t("menu.clear_recent"), self._clear_recent)
        self.recent_menu.setEnabled(bool(files))

    def _clear_recent(self) -> None:
        settings().setValue("recentFiles", [])
        self._rebuild_recent_menu()

    # ------------------------------------------------------------------ drag & drop
    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802
        if event.mimeData().hasUrls() and any(u.isLocalFile() for u in event.mimeData().urls()):
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802
        paths = [Path(u.toLocalFile()) for u in event.mimeData().urls() if u.isLocalFile()]
        if not paths:
            return
        event.acceptProposedAction()
        path = paths[0]
        suffix = path.suffix.lower()
        if suffix == ".sql":
            self.tabs.setCurrentIndex(TAB_SQL)
            self.sql_tab.open_file(path)
        elif suffix in (".csv", ".tsv", ".txt") and self.db.is_open:
            self.import_csv(str(path))
        elif suffix == ".json" and self.db.is_open:
            self.import_json(str(path))
        else:
            self.open_database(path)

    # ------------------------------------------------------------------ misc
    def show_error(self, exc: BaseException, context: str = "") -> None:
        """Show an error message box (errors are also in the SQL Log)."""
        log.warning("%s %s", context, exc)
        text = f"{context}\n\n{exc}" if context else str(exc)
        QMessageBox.critical(self, t("app.error"), text)

    def show_about(self) -> None:
        """Help > About."""
        QMessageBox.about(self, t("act.about"), t("about.text", name=APP_NAME,
                                                  version=__version__,
                                                  sqlite=self.db.sqlite_version()))

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        if self._busy:
            answer = QMessageBox.question(self, APP_NAME, t("msg.query_running_close"))
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
            self.sql_tab.wait_for_worker()
            QApplication.processEvents()
        if self.sql_tab.has_unsaved_pages():
            answer = QMessageBox.question(self, APP_NAME, t("msg.unsaved_sql"))
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
        if not self.confirm_discard():
            event.ignore()
            return
        self.er_tab.save_positions()
        settings().setValue("geometry", self.saveGeometry())
        settings().setValue("windowState", self.saveState())
        self.db.close()
        event.accept()
        QApplication.processEvents()
