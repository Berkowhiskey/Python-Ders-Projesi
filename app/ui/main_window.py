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
    QLabel,
    QMainWindow,
    QMessageBox,
    QTabWidget,
)

from app import APP_NAME
from app.core.database import DatabaseManager
from app.core.history import QueryHistory, default_history_path
from app.ui import preferences, theme
from app.ui.app_settings import settings
from app.ui.db_signals import DbSignals
from app.ui.dialogs.help_dialogs import AboutDialog
from app.ui.format_actions import FormatActionsMixin
from app.ui.i18n import load_language, t
from app.ui.main_actions import DatabaseActionsMixin
from app.ui.main_features import FeaturesMixin
from app.ui.main_menus import MenuMixin
from app.ui.tabs.browse_area import BrowseArea
from app.ui.tabs.browse_tab import BrowseTab
from app.ui.tabs.er_tab import ErTab
from app.ui.tabs.pragmas_tab import PragmasTab
from app.ui.tabs.sql_tab import SqlTab
from app.ui.tabs.structure_tab import StructureTab
from app.ui.widgets.edit_cell_dock import EditCellDock
from app.ui.widgets.history_dock import HistoryDock
from app.ui.widgets.plot_dock import PlotDock
from app.ui.widgets.schema_dock import SchemaDock
from app.ui.widgets.sql_log_dock import SqlLogDock

log = logging.getLogger(__name__)
MAX_RECENT = 10
DB_SUFFIXES = {".db", ".sqlite", ".sqlite3", ".db3", ".s3db", ".sl3"}
TAB_STRUCTURE, TAB_BROWSE, TAB_PRAGMAS, TAB_SQL, TAB_ER = range(5)


class MainWindow(MenuMixin, FeaturesMixin, FormatActionsMixin, DatabaseActionsMixin,
                 QMainWindow):
    """The PyDB Browser main window."""

    def __init__(self) -> None:
        super().__init__()
        load_language(settings().value("language", "tr"))
        theme.apply_theme(settings().value("theme", "light"))
        preferences.reset_cache()
        self.db = DatabaseManager()
        self._busy = False
        self._schema_pending = False
        self.signals = DbSignals(self.db, self)
        self.setAcceptDrops(True)
        self.resize(1280, 820)

        self.tabs = QTabWidget()
        self.structure_tab = StructureTab(self.db)
        self.browse_area = BrowseArea(self.db)
        self._cell_pane: BrowseTab = self.browse_area.primary
        self.pragmas_tab = PragmasTab(self.db)
        self.sql_tab = SqlTab(self.db)
        self.er_tab = ErTab(self.db)
        self.tabs.addTab(self.structure_tab, t("tab.structure"))
        self.tabs.addTab(self.browse_area, t("tab.browse"))
        self.tabs.addTab(self.pragmas_tab, t("tab.pragmas"))
        self.tabs.addTab(self.sql_tab, t("tab.sql"))
        self.tabs.addTab(self.er_tab, t("tab.er"))
        self.setCentralWidget(self.tabs)

        self.edit_cell_dock = EditCellDock(self)
        self.schema_dock = SchemaDock(self.db, self)
        self.sql_log_dock = SqlLogDock(self)
        self.history_dock = HistoryDock(QueryHistory(default_history_path()), self)
        self.plot_dock = PlotDock(self.plot_data, self)
        right = Qt.DockWidgetArea.RightDockWidgetArea
        self.addDockWidget(right, self.edit_cell_dock)
        self.addDockWidget(right, self.schema_dock)
        self.tabifyDockWidget(self.schema_dock, self.sql_log_dock)
        self.tabifyDockWidget(self.sql_log_dock, self.history_dock)
        self.tabifyDockWidget(self.history_dock, self.plot_dock)
        self.schema_dock.raise_()
        QTimer.singleShot(0, self.schema_dock.raise_)  # raise_ is ignored before show()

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
        self.apply_ui_font(preferences.current())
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
        st.create_view_requested.connect(self.create_view)
        st.create_trigger_requested.connect(self.create_trigger)
        self._connect_pane(self.browse_area.primary)
        self.browse_area.pane_added.connect(self._connect_pane)
        self.browse_area.active_changed.connect(lambda _p: self._on_active_pane_changed())
        self.edit_cell_dock.value_applied.connect(lambda v: self._cell_pane.apply_cell_value(v))
        self.pragmas_tab.status_message.connect(lambda m: self.statusBar().showMessage(m, 5000))
        self.sql_tab.executed.connect(self._on_sql_executed)
        self.sql_tab.export_result_requested.connect(self.export_result)
        self.er_tab.browse_requested.connect(self.browse_table)
        self.sql_tab.query_run.connect(self._on_query_run)
        self.sql_tab.running_changed.connect(lambda running: self.set_busy(running))
        self.sql_tab.favorite_requested.connect(self.save_favorite)
        self.history_dock.sql_requested.connect(self.open_sql_text)
        self.sql_tab.executed.connect(lambda _r: self.plot_dock.source_changed("sql"))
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
        for pane in self.browse_area.panes():
            pane.refresh_tables()
        self.pragmas_tab.refresh()
        self.er_tab.schema_changed()
        self._update_completion()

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

    def set_busy(self, busy: bool, message: str = "", lock_tabs: bool = True) -> None:
        """Lock everything that touches the database while a query, import or export runs.

        ``lock_tabs=False`` is for operations behind a modal dialog: disabling the current
        tab would make Qt switch to another one.
        """
        self._busy = busy
        sql_index = self.tabs.indexOf(self.sql_tab)
        for index in range(self.tabs.count()):
            if index != sql_index:
                self.tabs.setTabEnabled(index, not (busy and lock_tabs))
        self.edit_cell_dock.widget().setEnabled(not busy)
        self.setAcceptDrops(not busy)
        if busy:
            self.statusBar().showMessage(message or t("status.query_running"))
        else:
            self.statusBar().clearMessage()
            if self._schema_pending:
                self._schema_pending = False
                self._refresh_schema()
        self._update_state()

    # ------------------------------------------------------------------ browse panes (F31)
    @property
    def browse_tab(self) -> BrowseTab:
        """The active Browse Data pane."""
        return self.browse_area.active_pane()

    def _connect_pane(self, pane: BrowseTab) -> None:
        pane.current_cell_changed.connect(
            lambda value, editable, p=pane: self._on_pane_cell(p, value, editable))
        pane.cell_cleared.connect(lambda p=pane: self._on_pane_cleared(p))
        pane.fake_data_requested.connect(self.generate_test_data)
        pane.rows_replaced.connect(self.reload_browse_panes)
        pane.status_message.connect(lambda m: self.statusBar().showMessage(m, 5000))
        pane.model.modelReset.connect(
            lambda p=pane: p is self.browse_tab and self.plot_dock.source_changed("browse"))
        prefs = preferences.current()
        pane.model.set_display_options(prefs.chunk_size, prefs.null_text)

    def _on_pane_cell(self, pane: BrowseTab, value, editable: bool) -> None:
        self._cell_pane = pane
        self.edit_cell_dock.set_value(value, editable)

    def _on_pane_cleared(self, pane: BrowseTab) -> None:
        if pane is self._cell_pane:
            self.edit_cell_dock.clear()

    def _on_active_pane_changed(self) -> None:
        if self.plot_dock.isVisible():
            self.plot_dock.source_changed("browse")

    def reload_browse_panes(self) -> None:
        """Re-read every Browse pane (after SQL writes or Revert)."""
        for pane in self.browse_area.panes():
            pane.reload()

    def new_browse_pane(self) -> None:
        """View > New Browse pane: open another table side by side."""
        self.tabs.setCurrentWidget(self.browse_area)
        if self.browse_area.add_pane() is None:
            self.statusBar().showMessage(t("browse.max_panes"), 4000)

    def _on_tab_changed(self, _index: int) -> None:
        current = self.tabs.currentWidget()
        if current is self.er_tab:
            self.er_tab.ensure_built()
        if self.plot_dock.isVisible() and current in (self.browse_area, self.sql_tab):
            self.plot_dock.set_source("browse" if current is self.browse_area else "sql")

    def _on_sql_executed(self, result) -> None:
        if result.had_write and not result.had_ddl:
            self.reload_browse_panes()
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
            self.reload_browse_panes()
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
        AboutDialog(self).exec()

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
        self._start_restarted_instance()
        QApplication.processEvents()
