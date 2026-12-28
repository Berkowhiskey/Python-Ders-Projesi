"""JSON / Markdown / HTML export and JSON import actions of the main window (mixin)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from PySide6.QtWidgets import QFileDialog, QInputDialog, QMessageBox

from app import APP_NAME
from app.core import formats, schema
from app.core.formats import FORMAT_SUFFIX, JsonImportError
from app.core.progress import OperationCancelled
from app.ui.i18n import t
from app.ui.progress import run_with_progress


class FormatActionsMixin:
    """Needs ``self.db``, ``self.browse_tab``, ``show_error``, ``_last_dir``, ``statusBar``."""

    def _ask_export_path(self, fmt: str, stem: str) -> str:
        suffix = FORMAT_SUFFIX[fmt]
        path, _ = QFileDialog.getSaveFileName(self, t(f"act.export_{fmt}"),
                                              self._last_dir(stem + suffix), t(f"filter.{fmt}"))
        if path and not Path(path).suffix:
            path += suffix
        return path

    def export_table_format(self, fmt: str) -> None:
        """File > Export > Table as JSON / Markdown / HTML."""
        names = schema.list_tables(self.db) + schema.list_views(self.db)
        if not names:
            QMessageBox.information(self, APP_NAME, t("msg.no_tables"))
            return
        current = self.browse_tab.current_table()
        index = names.index(current) if current in names else 0
        table, ok = QInputDialog.getItem(self, t(f"act.export_{fmt}"), t("dlg.table"), names,
                                         index, False)
        if not ok:
            return
        path = self._ask_export_path(fmt, table)
        if not path:
            return
        try:
            count = run_with_progress(
                self, t("progress.export", name=Path(path).name),
                lambda progress: formats.export_table(self.db, table, path, fmt, progress))
        except OperationCancelled:
            self.statusBar().showMessage(t("status.export_cancelled"), 6000)
            return
        except (OSError, sqlite3.Error) as exc:
            self.show_error(exc, t("msg.export_failed"))
            return
        self.statusBar().showMessage(t("status.exported", n=count, path=path), 6000)

    def export_result(self, fmt: str, columns: list, rows: list) -> None:
        """Export the Execute SQL result grid (CSV uses the CSV options dialog)."""
        if fmt == "csv":
            self.export_query_result(columns, rows)
            return
        path = self._ask_export_path(fmt, "query")
        if not path:
            return
        try:
            count = formats.write_format(path, fmt, columns, rows, title=t("dlg.query_result"))
        except OSError as exc:
            self.show_error(exc, t("msg.export_failed"))
            return
        self.statusBar().showMessage(t("status.exported", n=count, path=path), 6000)

    def import_json(self, path: str | None = None) -> None:
        """File > Import > Table from JSON file."""
        if not path:
            path, _ = QFileDialog.getOpenFileName(self, t("act.import_json"), self._last_dir(),
                                                  t("filter.json"))
        if not path:
            return
        default = Path(path).stem.replace(" ", "_") or "json_data"
        table, ok = QInputDialog.getText(self, t("act.import_json"), t("json.table_name"),
                                         text=default)
        table = table.strip()
        if not ok or not table:
            return
        if table in schema.list_tables(self.db):
            answer = QMessageBox.question(self, APP_NAME, t("json.append", table=table))
            if answer != QMessageBox.StandardButton.Yes:
                return
        try:
            count = run_with_progress(
                self, t("progress.import", name=Path(path).name),
                lambda progress: formats.import_json(self.db, path, table, progress))
        except OperationCancelled:
            self.statusBar().showMessage(t("status.import_cancelled"), 6000)
            return
        except JsonImportError as exc:
            self.show_error(exc, t("json.invalid"))
            return
        except (OSError, sqlite3.Error) as exc:
            self.show_error(exc, t("msg.import_failed"))
            return
        self.browse_tab.refresh_tables()
        self.browse_table(table)
        self.statusBar().showMessage(t("json.done", n=count, table=table), 6000)
