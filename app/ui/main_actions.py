"""Main-window actions on the open database: schema editing, import/export, tools."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QMessageBox

from app import APP_NAME
from app.core import import_export, pragmas, schema, table_ops, view_ops
from app.core.backup import backup_database
from app.core.progress import OperationCancelled
from app.core.table_ops import ForeignKeysEnabledError
from app.core.utils import human_size
from app.ui.dialogs.create_index import CreateIndexDialog
from app.ui.dialogs.create_table import CreateTableDialog
from app.ui.dialogs.create_view import CreateTriggerDialog, CreateViewDialog
from app.ui.dialogs.export import ExportCsvDialog, ExportSqlDialog
from app.ui.dialogs.import_csv import ImportCsvDialog
from app.ui.dialogs.results import ResultsDialog
from app.ui.i18n import t
from app.ui.progress import run_with_progress

if TYPE_CHECKING:
    from app.core.database import DatabaseManager

TAB_BROWSE = 1


class _WaitCursor:
    def __enter__(self) -> None:
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)

    def __exit__(self, *_exc) -> None:
        QApplication.restoreOverrideCursor()


class DatabaseActionsMixin:
    """Mixed into MainWindow; expects ``self.db``, tabs and ``show_error``."""

    db: DatabaseManager

    # ------------------------------------------------------------------ structure
    def browse_table(self, name: str) -> None:
        """Show a table in Browse Data."""
        self.tabs.setCurrentIndex(TAB_BROWSE)
        self.browse_tab.select_table(name)

    def create_table(self) -> None:
        """Edit > Create Table."""
        if not self.db.is_open:
            return
        dialog = CreateTableDialog(parent=self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            table_ops.create_table(self.db, dialog.table_def())
        except sqlite3.Error as exc:
            self.show_error(exc)
            return
        self.statusBar().showMessage(t("status.table_created", name=dialog.table_def().name),
                                     5000)

    def modify_selected_table(self) -> None:
        """Edit > Modify Table (uses the Structure or Browse selection)."""
        selected = self.structure_tab.selected_object()
        if selected and selected[0] == "table":
            self.modify_table(selected[1])
        elif self.browse_tab.current_table() and \
                schema.object_type(self.db, self.browse_tab.current_table()) == "table":
            self.modify_table(self.browse_tab.current_table())
        else:
            QMessageBox.information(self, APP_NAME, t("msg.select_table"))

    def modify_table(self, name: str) -> None:
        """Open the Modify Table dialog for ``name`` and apply the change."""
        try:
            old = table_ops.load_table_def(self.db, name)
        except sqlite3.Error as exc:
            self.show_error(exc)
            return
        dialog = CreateTableDialog(old, parent=self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        new = dialog.table_def()
        try:
            warnings = table_ops.alter_table(self.db, old, new)
        except ForeignKeysEnabledError:
            warnings = self._alter_with_foreign_keys_off(old, new)
            if warnings is None:
                return
        except (sqlite3.Error, ValueError) as exc:
            self.show_error(exc, t("msg.modify_failed"))
            return
        if warnings:
            QMessageBox.warning(self, APP_NAME, t("msg.modify_warnings") + "\n\n"
                                + "\n".join(warnings))
        self.statusBar().showMessage(t("status.table_modified", name=new.name), 5000)

    def _alter_with_foreign_keys_off(self, old, new) -> list[str] | None:
        answer = QMessageBox.question(self, APP_NAME, t("msg.fk_rebuild"))
        if answer != QMessageBox.StandardButton.Yes:
            return None
        try:
            self.db.commit()
            pragmas.set_pragma(self.db, "foreign_keys", False)
            try:
                warnings = table_ops.alter_table(self.db, old, new)
                self.db.commit()
            except (sqlite3.Error, ValueError):
                self.db.rollback()
                raise
            finally:
                pragmas.set_pragma(self.db, "foreign_keys", True)
        except (sqlite3.Error, ValueError, RuntimeError) as exc:
            self.show_error(exc, t("msg.modify_failed"))
            return None
        violations = self.db.foreign_key_check()
        if violations:
            warnings.append(t("msg.fk_violations", n=len(violations)))
        return warnings

    def delete_selected_object(self) -> None:
        """Edit > Delete (the Structure tab selection)."""
        selected = self.structure_tab.selected_object()
        if selected:
            self.delete_object(*selected)
        else:
            QMessageBox.information(self, APP_NAME, t("msg.select_object"))

    def delete_object(self, obj_type: str, name: str) -> None:
        """Drop a table/view/index/trigger after confirmation."""
        answer = QMessageBox.question(
            self, t("struct.delete"), t("msg.confirm_delete", type=t(f"type.{obj_type}"),
                                        name=name)
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            table_ops.drop_object(self.db, obj_type, name)
        except (sqlite3.Error, ValueError) as exc:
            self.show_error(exc)
            return
        self.statusBar().showMessage(t("status.deleted", name=name), 5000)

    def create_index(self, table: str = "") -> None:
        """Edit > Create Index."""
        if not self.db.is_open:
            return
        tables = {name: schema.get_column_names(self.db, name)
                  for name in schema.list_tables(self.db)}
        if not tables:
            QMessageBox.information(self, APP_NAME, t("msg.no_tables"))
            return
        dialog = CreateIndexDialog(tables, table or self.browse_tab.current_table() or "", self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            table_ops.create_index(self.db, dialog.index_def())
        except (sqlite3.Error, ValueError) as exc:
            self.show_error(exc)
            return
        self.statusBar().showMessage(t("status.index_created", name=dialog.index_def().name),
                                     5000)

    def _names_for_completion(self) -> tuple[dict[str, list[str]], set[str]]:
        columns = {name: [c.name for c in cols]
                   for name, cols in schema.get_schema_map(self.db).items()}
        return columns, set(schema.list_views(self.db))

    def create_view(self) -> None:
        """Edit > Create View (the dialog stays open until the view works)."""
        if not self.db.is_open:
            return
        dialog = CreateViewDialog(*self._names_for_completion(), parent=self)
        while dialog.exec() == QDialog.DialogCode.Accepted:
            try:
                view_ops.create_view(self.db, dialog.view_name(), dialog.select_sql())
            except sqlite3.Error as exc:
                self.show_error(exc, t("msg.view_failed"))
                continue
            self.statusBar().showMessage(t("status.view_created", name=dialog.view_name()), 5000)
            return

    def create_trigger(self, table: str = "") -> None:
        """Edit > Create Trigger (the dialog stays open until the trigger compiles)."""
        if not self.db.is_open:
            return
        columns, views = self._names_for_completion()
        if not columns:
            QMessageBox.information(self, APP_NAME, t("msg.no_tables"))
            return
        dialog = CreateTriggerDialog(columns, views,
                                     table or self.browse_tab.current_table() or "", self)
        while dialog.exec() == QDialog.DialogCode.Accepted:
            trigger = dialog.trigger_def()
            try:
                view_ops.create_trigger(self.db, trigger)
            except sqlite3.Error as exc:
                self.show_error(exc, t("msg.trigger_failed"))
                continue
            self.statusBar().showMessage(t("status.trigger_created", name=trigger.name), 5000)
            return

    # ------------------------------------------------------------------ import
    def import_csv(self, path: str | None = None) -> None:
        """File > Import > CSV."""
        if not self.db.is_open:
            QMessageBox.information(self, APP_NAME, t("msg.no_database"))
            return
        if not path:
            path, _ = QFileDialog.getOpenFileName(self, t("act.import_csv"), self._last_dir(),
                                                  t("filter.csv"))
            if not path:
                return
        dialog = ImportCsvDialog(path, schema.list_tables(self.db), self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            count = run_with_progress(
                self, t("progress.import", name=Path(path).name),
                lambda progress: import_export.import_csv(
                    self.db, path, dialog.table_name(), dialog.options(),
                    create_table=dialog.create_new(), progress=progress))
        except OperationCancelled:
            self.statusBar().showMessage(t("status.import_cancelled"), 6000)
            return
        except (sqlite3.Error, OSError, ValueError, UnicodeDecodeError) as exc:
            self.show_error(exc, t("msg.import_failed"))
            return
        self.browse_tab.refresh_tables()
        self.browse_table(dialog.table_name())
        QMessageBox.information(self, APP_NAME, t("msg.import_done", n=count,
                                                  table=dialog.table_name()))

    def import_sql(self) -> None:
        """File > Import > SQL dump (executed statement by statement, revertible)."""
        path, _ = QFileDialog.getOpenFileName(self, t("act.import_sql"), self._last_dir(),
                                              t("filter.sql"))
        if not path:
            return
        if not self.db.is_open:
            target, _ = QFileDialog.getSaveFileName(
                self, t("msg.import_sql_new_db"), self._last_dir(Path(path).stem + ".db"),
                t("filter.db"))
            if not target:
                return
            try:
                self.db.create(target)
            except (sqlite3.Error, OSError) as exc:
                self.show_error(exc)
                return
            self._after_open(Path(target))
        elif QMessageBox.question(self, APP_NAME, t("msg.confirm_import_sql")) != \
                QMessageBox.StandardButton.Yes:
            return
        try:
            count = run_with_progress(
                self, t("progress.import", name=Path(path).name),
                lambda progress: import_export.import_sql_dump(self.db, path, progress=progress))
        except OperationCancelled:
            self.statusBar().showMessage(t("status.import_cancelled"), 6000)
            return
        except import_export.DumpImportError as exc:
            self.show_error(exc, t("msg.dump_failed", line=exc.line, sql=exc.sql[:200]))
            return
        except (OSError, UnicodeDecodeError) as exc:
            self.show_error(exc, t("msg.import_failed"))
            return
        QMessageBox.information(self, APP_NAME, t("msg.dump_done", n=count))

    # ------------------------------------------------------------------ export
    def export_csv(self) -> None:
        """File > Export > CSV (a table or view)."""
        names = [o.name for o in schema.list_objects(self.db) if o.type in ("table", "view")]
        if not names:
            QMessageBox.information(self, APP_NAME, t("msg.no_tables"))
            return
        dialog = ExportCsvDialog(names, self.browse_tab.current_table() or "", self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        path, _ = QFileDialog.getSaveFileName(self, t("act.export_csv"),
                                              self._last_dir(f"{dialog.table()}.csv"),
                                              t("filter.csv"))
        if not path:
            return
        try:
            count = run_with_progress(
                self, t("progress.export", name=Path(path).name),
                lambda progress: import_export.export_table_csv(
                    self.db, dialog.table(), path, dialog.options(), dialog.newline_value(),
                    progress))
        except OperationCancelled:
            self.statusBar().showMessage(t("status.export_cancelled"), 6000)
            return
        except (sqlite3.Error, OSError, LookupError, UnicodeEncodeError) as exc:
            self.show_error(exc, t("msg.export_failed"))
            return
        self.statusBar().showMessage(t("status.exported", n=count, path=path), 6000)

    def export_query_result(self, columns: list, rows: list) -> None:
        """Export the rows shown in the Execute SQL grid to CSV."""
        dialog = ExportCsvDialog([], parent=self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        path, _ = QFileDialog.getSaveFileName(self, t("act.export_csv"),
                                              self._last_dir("query.csv"), t("filter.csv"))
        if not path:
            return
        try:
            count = import_export.write_csv(path, columns, rows, dialog.options(),
                                            dialog.newline_value())
        except (OSError, LookupError, UnicodeEncodeError) as exc:
            self.show_error(exc, t("msg.export_failed"))
            return
        self.statusBar().showMessage(t("status.exported", n=count, path=path), 6000)

    def export_sql(self) -> None:
        """File > Export > SQL dump."""
        shadow = schema.shadow_tables(self.db)
        tables = [name for name in schema.list_tables(self.db) if name not in shadow]
        dialog = ExportSqlDialog(tables, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        name = self.db.path.stem if self.db.path else "dump"
        path, _ = QFileDialog.getSaveFileName(self, t("act.export_sql"),
                                              self._last_dir(f"{name}.sql"), t("filter.sql"))
        if not path:
            return
        try:
            count = run_with_progress(
                self, t("progress.export", name=Path(path).name),
                lambda progress: import_export.export_sql_dump(
                    self.db, path, tables=dialog.selected_tables(),
                    include_data=dialog.include_data(), include_schema=dialog.include_schema(),
                    include_other_objects=dialog.include_other_objects(), progress=progress))
        except OperationCancelled:
            self.statusBar().showMessage(t("status.export_cancelled"), 6000)
            return
        except (sqlite3.Error, OSError) as exc:
            self.show_error(exc, t("msg.export_failed"))
            return
        self.statusBar().showMessage(t("status.dump_exported", n=count, path=path), 6000)

    # ------------------------------------------------------------------ tools
    def backup(self) -> None:
        """File > Back Up: copy the database next to the original file, without questions."""
        if self.db.path is None:
            return
        try:
            with _WaitCursor():
                path = backup_database(self.db)
        except (sqlite3.Error, OSError) as exc:
            self.show_error(exc, t("msg.backup_failed"))
            return
        key = "status.backup_pending" if self.db.in_transaction else "status.backup_done"
        self.statusBar().showMessage(t(key, name=path.name, size=human_size(path.stat().st_size)),
                                     10_000)

    def compact_database(self) -> None:
        """Tools > Compact Database (VACUUM; needs no pending changes)."""
        if self.db.in_transaction:
            if QMessageBox.question(self, APP_NAME, t("msg.commit_first_vacuum")) != \
                    QMessageBox.StandardButton.Yes:
                return
            if not self.write_changes():
                return
        before = self.db.path.stat().st_size if self.db.path else 0
        try:
            with _WaitCursor():
                self.db.vacuum()
        except sqlite3.Error as exc:
            self.show_error(exc)
            return
        after = self.db.path.stat().st_size if self.db.path else 0
        ResultsDialog(t("act.vacuum"), t("msg.vacuum_done", before=human_size(before),
                                                after=human_size(after)),
                      parent=self).exec()

    def integrity_check(self) -> None:
        """Tools > Integrity Check."""
        try:
            with _WaitCursor():
                result = self.db.integrity_check()
        except sqlite3.Error as exc:
            self.show_error(exc)
            return
        ok = result == ["ok"]
        message = t("msg.integrity_ok") if ok else t("msg.integrity_bad", n=len(result))
        rows = [] if ok else [(line,) for line in result]
        ResultsDialog(t("act.integrity"), message, ["integrity_check"], rows, self).exec()

    def foreign_key_check(self) -> None:
        """Tools > Foreign Key Check."""
        try:
            rows = self.db.foreign_key_check()
        except sqlite3.Error as exc:
            self.show_error(exc)
            return
        message = t("msg.fk_ok") if not rows else t("msg.fk_bad", n=len(rows))
        ResultsDialog(t("act.fk_check"), message,
                      [t("col.table"), "rowid", t("col.parent"), "fkid"], rows, self).exec()
