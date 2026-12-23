"""PyDB Browser entry point.

Usage:
    python main.py [database.db]
    python main.py --smoke-test [database.db]   # build the window, exercise tabs, exit 0
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
import tempfile
import time
import traceback
from pathlib import Path

from PySide6.QtCore import QLibraryInfo, QSettings, QTimer, QTranslator
from PySide6.QtWidgets import QApplication, QMessageBox

from app import APP_NAME, __version__
from app.core.utils import app_data_dir

LOG_DIR = app_data_dir()
LOG_FILE = LOG_DIR / "pydbbrowser.log"
log = logging.getLogger("pydbbrowser")


def setup_logging() -> None:
    """Log to a file in the user's home directory (falls back to stderr)."""
    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stderr)]
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(LOG_FILE, encoding="utf-8"))
    except OSError:
        pass
    logging.basicConfig(level=logging.INFO, handlers=handlers,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def install_excepthook(smoke_test: bool) -> None:
    """Show unexpected exceptions in a dialog instead of crashing."""

    def hook(exc_type, exc, tb) -> None:
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        log.error("Unhandled exception:\n%s", text)
        if smoke_test:
            QApplication.instance().exit(1)
            return
        from app.ui.i18n import t

        box = QMessageBox(QMessageBox.Icon.Critical, t("app.error"),
                          t("msg.unexpected", log=LOG_FILE))
        box.setDetailedText(text)
        box.exec()

    sys.excepthook = hook


def run_smoke_test(window, app: QApplication, db_path: str | None) -> None:
    """Exercise the main window (all tabs, docks and dialogs) and quit after ~1 s."""
    from app.core import schema, table_ops
    from app.ui.dialogs.create_index import CreateIndexDialog
    from app.ui.dialogs.create_table import CreateTableDialog
    from app.ui.dialogs.export import ExportCsvDialog, ExportSqlDialog
    from app.ui.dialogs.import_csv import ImportCsvDialog

    tmp = Path(tempfile.mkdtemp(prefix="pydb_smoke_"))
    if db_path is None:
        sys.path.insert(0, str(Path(__file__).resolve().parent / "sample_data"))
        from create_sample_db import create_sample_db

        db_path = str(create_sample_db(tmp / "demo.db"))

    def steps() -> None:
        try:
            assert window.open_database(db_path), "could not open database"
            db = window.db
            for index in range(window.tabs.count()):
                window.tabs.setCurrentIndex(index)
                app.processEvents()
            tables = schema.list_tables(db)
            for name in tables + schema.list_views(db):
                window.browse_table(name)
                app.processEvents()
            if tables:
                window.browse_table(tables[0])
                window.browse_tab.select_cell(0, 0)
                window.browse_tab.header.set_filter_text(0, ">0")
                window.browse_tab.model.set_filters({window.browse_tab.model.columns[0]: ">0"})
                window.browse_tab.model.sort(0)
                dialogs = [
                    CreateTableDialog(parent=window),
                    CreateTableDialog(table_ops.load_table_def(db, tables[0]), parent=window),
                    CreateIndexDialog({t: schema.get_column_names(db, t) for t in tables},
                                      tables[0], window),
                    ExportCsvDialog(tables, tables[0], window),
                    ExportSqlDialog(tables, window),
                ]
                csv_path = tmp / "smoke.csv"
                csv_path.write_text("ad;sayı\nÇağla;1\n", encoding="utf-8")
                dialogs.append(ImportCsvDialog(str(csv_path), tables, window))
                for dialog in dialogs:
                    dialog.show()
                    app.processEvents()
                    dialog.close()
            window.show_er_diagram()
            app.processEvents()
            assert window.er_tab.view.items_by_name or not tables, "ER diagram is empty"
            assert window.er_tab.view.export(tmp / "er.png"), "ER export failed"
            window.tabs.setCurrentIndex(3)
            result = window.sql_tab.run_sql(
                "SELECT 1 AS bir, 'İ;ş' AS metin; CREATE TABLE smoke_t (a); "
                "INSERT INTO smoke_t VALUES (1);"
            )
            assert result is not None and result.error is None, "SQL execution failed"
            app.processEvents()
            assert db.in_transaction, "write did not start a transaction"
            window.show_plot()
            app.processEvents()
            assert window.plot_dock.canvas is not None, "plot dock did not draw"
            page = window.sql_tab.current_page()
            page.find_bar.show_bar(replace=True)
            page.editor.format_sql()
            window.sql_tab.explain_current()
            from app.core.stats import database_stats
            from app.ui.dialogs.stats_dialog import StatsDialog

            stats_dialog = StatsDialog(database_stats(db), window)
            stats_dialog.show()
            app.processEvents()
            stats_dialog.close()
            from app.core import fake_data
            from app.ui.dialogs.fake_data_dialog import FakeDataDialog
            from app.ui.dialogs.preferences_dialog import PreferencesDialog
            from app.ui.preferences import current as current_preferences

            assert fake_data.insert_fake_rows(db, tables[0], 20) > 0, "no test data inserted"
            window.new_browse_pane()
            app.processEvents()
            assert len(window.browse_area.panes()) == 2, "second browse pane missing"
            window.browse_area.panes()[1].close_requested.emit()
            from app.ui.dialogs.help_dialogs import AboutDialog, ShortcutsDialog

            for help_dialog in (ShortcutsDialog(window), AboutDialog(window),
                                FakeDataDialog(db, tables, tables[0], window),
                                PreferencesDialog(current_preferences(), window)):
                help_dialog.show()
                app.processEvents()
                help_dialog.close()
            page = window.sql_tab.current_page()
            page.editor.setPlainText("WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL "
                                     "SELECT x + 1 FROM c) SELECT COUNT(*) FROM c;")
            window.sql_tab.run_all()
            assert window.sql_tab.is_running(), "background query did not start"
            app.processEvents()
            window.sql_tab.cancel()
            deadline = time.monotonic() + 5
            while window.sql_tab.is_running() and time.monotonic() < deadline:
                app.processEvents()
                time.sleep(0.01)
            assert not window.sql_tab.is_running(), "background query was not cancelled"
            window.pragmas_tab.refresh()
            db.rollback()
            app.processEvents()
            log.info("Smoke test passed")
        except Exception:  # noqa: BLE001 - report any failure through the exit code
            log.error("Smoke test failed:\n%s", traceback.format_exc())
            app.exit(1)
            return
        QTimer.singleShot(1000, lambda: (window.close(), app.exit(0)))

    QTimer.singleShot(0, steps)


def main(argv: list[str] | None = None) -> int:
    """Start the application; returns the process exit code."""
    parser = argparse.ArgumentParser(prog="pydbbrowser", description=APP_NAME)
    parser.add_argument("database", nargs="?", help="SQLite database file to open")
    parser.add_argument("--smoke-test", action="store_true",
                        help="build the main window, exercise it and exit")
    args = parser.parse_args(argv)

    setup_logging()
    app = QApplication(sys.argv[:1])
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setOrganizationName("PyDBBrowser")
    app.setStyle("Fusion")
    install_excepthook(args.smoke_test)
    if args.smoke_test:  # keep the user's real settings (recent files, layout) untouched
        os.environ["PYDB_DATA_DIR"] = tempfile.mkdtemp(prefix="pydb_data_")
        QSettings.setDefaultFormat(QSettings.Format.IniFormat)
        QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope,
                          tempfile.mkdtemp(prefix="pydb_settings_"))

    from app.ui.main_window import MainWindow, settings

    language = str(settings().value("language", "tr"))
    translator = QTranslator(app)  # standard Qt buttons (Cancel, Save...) in the UI language
    if translator.load(f"qtbase_{language}",
                       QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
        app.installTranslator(translator)

    window = MainWindow()
    window.show()
    if args.smoke_test:
        run_smoke_test(window, app, args.database)
    elif args.database:
        QTimer.singleShot(0, lambda: window.open_database(args.database))
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
