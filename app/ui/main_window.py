"""Main window: menus, toolbar, tabs, docks, file handling and dirty-state tracking."""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, QTimer
from PySide6.QtGui import QAction, QCloseEvent, QDragEnterEvent, QDropEvent, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QStyle,
    QTabWidget,
)

from app import APP_NAME, __version__
from app.core.database import DatabaseManager
from app.ui.db_signals import DbSignals
from app.ui.i18n import load_language, t
from app.ui.main_actions import DatabaseActionsMixin
from app.ui.tabs.browse_tab import BrowseTab
from app.ui.tabs.pragmas_tab import PragmasTab
from app.ui.tabs.sql_tab import SqlTab
from app.ui.tabs.structure_tab import StructureTab
from app.ui.widgets.edit_cell_dock import EditCellDock
from app.ui.widgets.schema_dock import SchemaDock
from app.ui.widgets.sql_log_dock import SqlLogDock

log = logging.getLogger(__name__)
MAX_RECENT = 10
DB_SUFFIXES = {".db", ".sqlite", ".sqlite3", ".db3", ".s3db", ".sl3"}
TAB_STRUCTURE, TAB_BROWSE, TAB_PRAGMAS, TAB_SQL = range(4)


def settings() -> QSettings:
    """Application settings store."""
    return QSettings("PyDBBrowser", "PyDBBrowser")


class MainWindow(DatabaseActionsMixin, QMainWindow):
    """The PyDB Browser main window."""

    def __init__(self) -> None:
        super().__init__()
        load_language(settings().value("language", "tr"))
        self.db = DatabaseManager()
        self.signals = DbSignals(self.db, self)
        self.setAcceptDrops(True)
        self.resize(1280, 820)

        self.tabs = QTabWidget()
        self.structure_tab = StructureTab(self.db)
        self.browse_tab = BrowseTab(self.db)
        self.pragmas_tab = PragmasTab(self.db)
        self.sql_tab = SqlTab(self.db)
        self.tabs.addTab(self.structure_tab, t("tab.structure"))
        self.tabs.addTab(self.browse_tab, t("tab.browse"))
        self.tabs.addTab(self.pragmas_tab, t("tab.pragmas"))
        self.tabs.addTab(self.sql_tab, t("tab.sql"))
        self.setCentralWidget(self.tabs)

        self.edit_cell_dock = EditCellDock(self)
        self.schema_dock = SchemaDock(self.db, self)
        self.sql_log_dock = SqlLogDock(self)
        right = Qt.DockWidgetArea.RightDockWidgetArea
        self.addDockWidget(right, self.edit_cell_dock)
        self.addDockWidget(right, self.schema_dock)
        self.tabifyDockWidget(self.schema_dock, self.sql_log_dock)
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

    # ------------------------------------------------------------------ UI setup
    def _action(self, text_key: str, slot, shortcut=None, icon=None, tip_key=None) -> QAction:
        action = QAction(t(text_key), self)
        if shortcut is not None:
            if isinstance(shortcut, list):
                action.setShortcuts([QKeySequence(s) for s in shortcut])
            else:
                action.setShortcut(QKeySequence(shortcut))
        if icon is not None:
            action.setIcon(self.style().standardIcon(icon))
        if tip_key:
            action.setStatusTip(t(tip_key))
        action.triggered.connect(slot)
        return action

    def _create_actions(self) -> None:
        sp = QStyle.StandardPixmap
        self.new_action = self._action("act.new", self.new_database, QKeySequence.StandardKey.New,
                                       sp.SP_FileIcon, "tip.new")
        self.open_action = self._action("act.open", self.open_database_dialog,
                                        QKeySequence.StandardKey.Open, sp.SP_DialogOpenButton,
                                        "tip.open")
        self.close_action = self._action("act.close", self.close_database,
                                         ["Ctrl+F4", "Ctrl+W"], sp.SP_DialogCloseButton)
        self.write_action = self._action("act.write", self.write_changes,
                                         QKeySequence.StandardKey.Save, sp.SP_DialogSaveButton,
                                         "tip.write")
        self.revert_action = self._action("act.revert", self.revert_changes, None,
                                          sp.SP_DialogResetButton, "tip.revert")
        self.quit_action = self._action("act.quit", self.close, QKeySequence.StandardKey.Quit)
        self.import_csv_action = self._action("act.import_csv", self.import_csv)
        self.import_sql_action = self._action("act.import_sql", self.import_sql)
        self.export_csv_action = self._action("act.export_csv", self.export_csv)
        self.export_sql_action = self._action("act.export_sql", self.export_sql)
        self.create_table_action = self._action("act.create_table", self.create_table,
                                                None, sp.SP_FileDialogNewFolder)
        self.modify_table_action = self._action("act.modify_table", self.modify_selected_table)
        self.delete_object_action = self._action("act.delete_object", self.delete_selected_object)
        self.create_index_action = self._action("act.create_index",
                                                lambda: self.create_index(""))
        self.vacuum_action = self._action("act.vacuum", self.compact_database)
        self.integrity_action = self._action("act.integrity", self.integrity_check)
        self.fk_check_action = self._action("act.fk_check", self.foreign_key_check)
        self.about_action = self._action("act.about", self.show_about)
        self.db_actions = [
            self.close_action, self.import_csv_action, self.export_csv_action,
            self.export_sql_action, self.create_table_action, self.modify_table_action,
            self.delete_object_action, self.create_index_action, self.vacuum_action,
            self.integrity_action, self.fk_check_action,
        ]

    def _create_menus(self) -> None:
        bar = self.menuBar()
        file_menu = bar.addMenu(t("menu.file"))
        for action in (self.new_action, self.open_action):
            file_menu.addAction(action)
        self.recent_menu = file_menu.addMenu(t("menu.recent"))
        file_menu.addAction(self.close_action)
        file_menu.addSeparator()
        file_menu.addAction(self.write_action)
        file_menu.addAction(self.revert_action)
        file_menu.addSeparator()
        import_menu = file_menu.addMenu(t("menu.import"))
        import_menu.addAction(self.import_csv_action)
        import_menu.addAction(self.import_sql_action)
        export_menu = file_menu.addMenu(t("menu.export"))
        export_menu.addAction(self.export_csv_action)
        export_menu.addAction(self.export_sql_action)
        file_menu.addSeparator()
        file_menu.addAction(self.quit_action)

        edit_menu = bar.addMenu(t("menu.edit"))
        for action in (self.create_table_action, self.modify_table_action,
                       self.delete_object_action):
            edit_menu.addAction(action)
        edit_menu.addSeparator()
        edit_menu.addAction(self.create_index_action)

        view_menu = bar.addMenu(t("menu.view"))
        for dock in (self.edit_cell_dock, self.schema_dock, self.sql_log_dock):
            view_menu.addAction(dock.toggleViewAction())

        tools_menu = bar.addMenu(t("menu.tools"))
        for action in (self.vacuum_action, self.integrity_action, self.fk_check_action):
            tools_menu.addAction(action)

        help_menu = bar.addMenu(t("menu.help"))
        help_menu.addAction(self.about_action)
        self._rebuild_recent_menu()

    def _create_toolbar(self) -> None:
        toolbar = self.addToolBar(t("toolbar.main"))
        toolbar.setObjectName("MainToolbar")
        toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        for action in (self.new_action, self.open_action, self.write_action, self.revert_action):
            toolbar.addAction(action)
        toolbar.addSeparator()
        toolbar.addAction(self.create_table_action)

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
        self.sql_tab.export_result_requested.connect(self.export_query_result)

    # ------------------------------------------------------------------ state
    def _refresh_schema(self) -> None:
        """Single entry point for every schema view (rule: one schema_changed signal)."""
        self.structure_tab.refresh()
        self.schema_dock.refresh()
        self.browse_tab.refresh_tables()
        self.pragmas_tab.refresh()

    def _update_state(self) -> None:
        is_open = self.db.is_open
        dirty = self.db.in_transaction
        for action in self.db_actions:
            action.setEnabled(is_open)
        self.write_action.setEnabled(dirty)
        self.revert_action.setEnabled(dirty)
        name = self.db.path.name if self.db.path else ""
        title = f"{APP_NAME} - {name}" if is_open else APP_NAME
        self.setWindowTitle(title + (" *" if dirty else ""))
        self.path_label.setText(str(self.db.path) if self.db.path else t("status.no_db"))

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
        if self.sql_tab.has_unsaved_pages():
            answer = QMessageBox.question(self, APP_NAME, t("msg.unsaved_sql"))
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
        if not self.confirm_discard():
            event.ignore()
            return
        settings().setValue("geometry", self.saveGeometry())
        settings().setValue("windowState", self.saveState())
        self.db.close()
        event.accept()
        QApplication.processEvents()
