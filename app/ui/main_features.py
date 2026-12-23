"""Phase 2 feature actions of the main window: themes, history, completion, ER (mixin)."""

from __future__ import annotations

import logging
import sqlite3
import sys
from pathlib import Path

from PySide6.QtCore import QProcess, Qt
from PySide6.QtWidgets import QApplication, QInputDialog, QMessageBox

from app import APP_NAME
from app.core import fake_data, schema
from app.core.stats import database_stats
from app.ui import preferences, theme
from app.ui.app_settings import settings
from app.ui.dialogs.fake_data_dialog import FakeDataDialog
from app.ui.dialogs.help_dialogs import ShortcutsDialog
from app.ui.dialogs.preferences_dialog import PreferencesDialog
from app.ui.dialogs.stats_dialog import StatsDialog
from app.ui.i18n import current_language, t
from app.ui.widgets.sql_editor import SqlEditor

log = logging.getLogger(__name__)
PLOT_MAX_ROWS = 50_000
MAIN_SCRIPT = Path(__file__).resolve().parents[2] / "main.py"


class FeaturesMixin:
    """Needs the widgets created by :class:`MainWindow`."""

    def show_er_diagram(self) -> None:
        """Tools > ER Diagram: switch to the diagram tab."""
        self.tabs.setCurrentWidget(self.er_tab)
        self.er_tab.ensure_built()

    def set_theme(self, name: str) -> None:
        """View > Theme: switch between light and dark immediately and remember it."""
        active = theme.apply_theme(name)
        settings().setValue("theme", active)
        self.theme_actions[active].setChecked(True)
        colors = theme.editor_colors()
        for editor in self.findChildren(SqlEditor):
            editor.set_colors(colors)
        self.er_tab.view.scene().update()
        if self.plot_dock.canvas is not None:
            self.plot_dock.draw()
        self.statusBar().showMessage(t("status.theme", name=t(f"theme.{active}")), 3000)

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

    def plot_data(self, source: str, load_all: bool) -> tuple[str, list[str], list]:
        """Data for the Plot dock: the SQL result grid or the Browse Data grid."""
        if source == "sql":
            model = self.sql_tab.current_page().result_model
            return t("plot.source_sql"), model.columns, model.rows
        model = self.browse_tab.model
        if load_all and not self._busy:
            model.fetch_all_until(PLOT_MAX_ROWS)
        width = model.columnCount()
        rows = [[model.value(r, c) for c in range(width)] for r in range(model.rowCount())]
        return model.table or "", model.columns, rows

    def show_plot(self) -> None:
        """View > Plot: open the plot dock for the visible grid."""
        self.plot_dock.show()
        self.plot_dock.raise_()
        self.plot_dock.set_source("sql" if self.tabs.currentWidget() is self.sql_tab
                                  else "browse")

    def show_stats(self) -> None:
        """Tools > Database Statistics."""
        if not self.db.is_open:
            return
        try:
            stats = database_stats(self.db)
        except sqlite3.Error as exc:
            self.show_error(exc)
            return
        StatsDialog(stats, self).exec()

    # ------------------------------------------------------------------ language (F26)
    def set_language(self, code: str) -> None:
        """View > Language: store the choice and offer to restart the application."""
        self.language_actions[code].setChecked(True)
        if code == current_language():
            return
        settings().setValue("language", code)
        answer = QMessageBox.question(self, APP_NAME, t("msg.restart_language"))
        if answer == QMessageBox.StandardButton.Yes:
            self.restart_application()
        else:
            self.statusBar().showMessage(t("status.language_next_start"), 6000)

    def restart_application(self) -> bool:
        """Close the window (asking about unsaved work) and start a new instance."""
        args = [str(MAIN_SCRIPT)]
        if self.db.path is not None:
            args.append(str(self.db.path))
        self._restart_args = args
        if not self.close():
            self._restart_args = None
            return False
        return True

    def _start_restarted_instance(self) -> None:
        """Called from closeEvent once the window really closes."""
        args = getattr(self, "_restart_args", None)
        if args:
            self._restart_args = None
            QProcess.startDetached(sys.executable, args)

    def show_shortcuts(self) -> None:
        """Help > Keyboard Shortcuts (F1)."""
        ShortcutsDialog(self).exec()

    # ------------------------------------------------------------------ preferences (F29)
    def show_preferences(self) -> None:
        """Edit > Preferences."""
        dialog = PreferencesDialog(preferences.current(), self)
        if dialog.exec() == PreferencesDialog.DialogCode.Accepted:
            self.apply_preferences(preferences.save(dialog.preferences()))

    def apply_ui_font(self, prefs: preferences.Preferences) -> None:
        """Interface font size (0 = the size the application started with)."""
        app = QApplication.instance()
        if not hasattr(self, "_system_font_size"):
            self._system_font_size = app.font().pointSize()
        size = prefs.ui_font_size or self._system_font_size
        if app.font().pointSize() != size:
            font = app.font()
            font.setPointSize(size)
            app.setFont(font)

    def apply_preferences(self, prefs: preferences.Preferences) -> None:
        """Apply preferences to every open widget immediately."""
        self.apply_ui_font(prefs)
        for editor in self.findChildren(SqlEditor):
            editor.set_font_size(prefs.editor_font_size)
        for pane in self.browse_area.panes():
            pane.model.set_display_options(prefs.chunk_size, prefs.null_text)
        for page in self.sql_tab.pages():
            page.result_model.null_text = prefs.null_text
            page.result_view.viewport().update()
        self.statusBar().showMessage(t("status.preferences_saved"), 4000)

    # ------------------------------------------------------------------ test data (F30)
    def generate_test_data(self, table: str = "") -> None:
        """Tools > Generate Test Data: insert realistic fake rows into a table."""
        tables = schema.list_tables(self.db) if self.db.is_open else []
        if not tables:
            QMessageBox.information(self, APP_NAME, t("msg.no_tables"))
            return
        current = table or self.browse_tab.current_table() or ""
        dialog = FakeDataDialog(self.db, tables, current, self)
        if dialog.exec() != FakeDataDialog.DialogCode.Accepted:
            return
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            inserted = fake_data.insert_fake_rows(self.db, dialog.table(), dialog.count())
        except ValueError as exc:
            QMessageBox.warning(self, APP_NAME, t("fake.missing_parent", tables=str(exc)))
            return
        except sqlite3.Error as exc:
            self.show_error(exc)
            return
        finally:
            QApplication.restoreOverrideCursor()
        self.browse_table(dialog.table())
        self.statusBar().showMessage(t("fake.done", n=inserted, table=dialog.table()), 8000)
