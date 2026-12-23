"""Execute SQL tab: several editor tabs, result grid and message pane."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QElapsedTimer, Qt, QTimer, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTabWidget,
    QMenu,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from app.core import query
from app.core.database import DatabaseManager
from app.core.query import ScriptResult
from app.core.utils import needs_no_transaction, split_sql_statements
from app.ui.i18n import t
from app.ui.query_worker import QueryWorker
from app.ui.tabs.sql_page import SqlPage


class SqlTab(QWidget):
    """Container of SQL pages with run/open/save actions."""

    executed = Signal(object)  # ScriptResult
    query_run = Signal(str)  # SQL text about to be executed (for the history)
    favorite_requested = Signal(str)
    export_result_requested = Signal(list, list)  # columns, rows
    running_changed = Signal(bool)  # a background query started / finished

    def __init__(self, db: DatabaseManager, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._db = db
        self._counter = 0
        self._schema: tuple[dict[str, list[str]], set[str]] = ({}, set())
        self._worker: QueryWorker | None = None
        self._running_page: SqlPage | None = None
        self._done_count = self._total_count = 0
        self._clock = QElapsedTimer()
        self._tick = QTimer(self)
        self._tick.setInterval(100)
        self._tick.timeout.connect(self._update_elapsed)
        layout = QVBoxLayout(self)
        bar = QHBoxLayout()
        self.run_button = QPushButton(t("sql.run_all"))
        self.run_button.setToolTip("F5 / Ctrl+Return / Ctrl+R")
        self.run_line_button = QPushButton(t("sql.run_current"))
        self.run_line_button.setToolTip("Shift+F5")
        open_button = QPushButton(t("sql.open"))
        save_button = QPushButton(t("sql.save"))
        save_as_button = QPushButton(t("sql.save_as"))
        self.export_button = QPushButton(t("sql.export_result"))
        self.favorite_button = QPushButton("★ " + t("sql.save_favorite"))
        self.favorite_button.setToolTip(t("sql.save_favorite_tip"))
        self.favorite_button.clicked.connect(self._on_favorite_clicked)
        self.run_button.clicked.connect(self.run_all)
        self.run_line_button.clicked.connect(self.run_current)
        open_button.clicked.connect(self._on_open_clicked)
        save_button.clicked.connect(lambda: self.save_current(save_as=False))
        save_as_button.clicked.connect(lambda: self.save_current(save_as=True))
        self.export_button.clicked.connect(self._on_export_clicked)
        self.stop_button = QPushButton("■ " + t("sql.stop"))
        self.stop_button.setToolTip(t("sql.stop_tip"))
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(self.cancel)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setMaximumWidth(90)
        self.progress.setMaximumHeight(14)
        self.progress.setVisible(False)
        self.elapsed_label = QLabel()
        self.editor_button = QToolButton()
        self.editor_button.setText(t("edit.menu"))
        self.editor_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        editor_menu = QMenu(self.editor_button)
        page = self.current_page
        editor_menu.addAction(t("edit.find") + "\tCtrl+F", lambda: page().find_bar.show_bar(False))
        editor_menu.addAction(t("edit.replace") + "\tCtrl+H", lambda: page().find_bar.show_bar(True))
        editor_menu.addAction(t("edit.comment") + "\tCtrl+/", lambda: page().editor.toggle_comment())
        editor_menu.addAction(t("edit.format") + "\tCtrl+Shift+F", lambda: page().editor.format_sql())
        self.editor_button.setMenu(editor_menu)
        for button in (self.run_button, self.run_line_button, self.stop_button, open_button,
                       save_button, save_as_button, self.favorite_button):
            bar.addWidget(button)
        bar.addWidget(self.editor_button)
        bar.addWidget(self.progress)
        bar.addWidget(self.elapsed_label)
        bar.addStretch()
        bar.addWidget(self.export_button)
        layout.addLayout(bar)

        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.tabCloseRequested.connect(self._on_tab_close_requested)
        add_button = QToolButton()
        add_button.setText("+")
        add_button.setToolTip(t("sql.new_tab") + " (Ctrl+T)")
        add_button.clicked.connect(lambda: self.new_page())
        self.tabs.setCornerWidget(add_button, Qt.Corner.TopRightCorner)
        layout.addWidget(self.tabs)
        self.new_page()

        context = Qt.ShortcutContext.WidgetWithChildrenShortcut
        for keys, slot in (("F5", self.run_all), ("Ctrl+Return", self.run_all),
                           ("Ctrl+Enter", self.run_all), ("Ctrl+R", self.run_all),
                           ("Shift+F5", self.run_current), ("Ctrl+T", self.new_page),
                           ("Ctrl+Shift+T", self._on_open_clicked)):
            shortcut = QShortcut(QKeySequence(keys), self, slot)
            shortcut.setContext(context)
        # Escape only while a query runs (otherwise it belongs to the completer popup)
        self._stop_shortcut = QShortcut(QKeySequence("Escape"), self, self.cancel)
        self._stop_shortcut.setContext(context)
        self._stop_shortcut.setEnabled(False)

    # ------------------------------------------------------------------ pages
    def current_page(self) -> SqlPage:
        """The visible SQL page."""
        return self.tabs.currentWidget()  # type: ignore[return-value]

    def pages(self) -> list[SqlPage]:
        """All SQL pages."""
        return [self.tabs.widget(i) for i in range(self.tabs.count())]  # type: ignore[misc]

    def new_page(self, text: str = "", path: Path | None = None) -> SqlPage:
        """Open a new editor tab."""
        self._counter += 1
        page = SqlPage(self._counter)
        page.path = path
        page.editor.set_schema(*self._schema)
        page.editor.setPlainText(text)
        page.editor.document().setModified(False)
        page.title_changed.connect(lambda p=page: self._update_title(p))
        index = self.tabs.addTab(page, page.title())
        self.tabs.setCurrentIndex(index)
        page.editor.setFocus()
        return page

    def _update_title(self, page: SqlPage) -> None:
        index = self.tabs.indexOf(page)
        if index >= 0:
            self.tabs.setTabText(index, page.title())
            self.tabs.setTabToolTip(index, str(page.path or ""))

    def _on_tab_close_requested(self, index: int) -> None:
        page = self.tabs.widget(index)
        if page is self._running_page:
            QMessageBox.information(self, t("app.name"), t("sql.busy_close"))
            return
        if page.is_modified():
            answer = QMessageBox.question(
                self, t("sql.close_tab"), t("sql.confirm_close_tab", name=page.title()),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        self.tabs.removeTab(index)
        page.deleteLater()
        if self.tabs.count() == 0:
            self.new_page()

    def set_schema(self, columns: dict[str, list[str]], views: set[str]) -> None:
        """Update auto-completion names in every editor."""
        self._schema = (columns, views)
        for page in self.pages():
            page.editor.set_schema(columns, views)

    def has_unsaved_pages(self) -> bool:
        """True if any page with a file has unsaved modifications."""
        return any(p.is_modified() and p.path is not None for p in self.pages())

    # ------------------------------------------------------------------ files
    def open_file(self, path: str | Path) -> None:
        """Open an .sql file in a new tab."""
        target = Path(path)
        try:
            text = target.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            QMessageBox.critical(self, t("app.error"), str(exc))
            return
        page = self.current_page()
        if page and not page.editor.toPlainText().strip() and page.path is None:
            page.path = target
            page.editor.setPlainText(text)
            page.editor.document().setModified(False)
            self._update_title(page)
        else:
            self.new_page(text, target)

    def open_text(self, sql: str) -> None:
        """Put SQL into the current editor if it is empty, otherwise into a new tab."""
        page = self.current_page()
        if page and not page.editor.toPlainText().strip():
            page.editor.setPlainText(sql)
        else:
            page = self.new_page(sql)
            page.editor.document().setModified(True)
        page.editor.setFocus()

    def _on_favorite_clicked(self) -> None:
        page = self.current_page()
        text, _line = page.editor.selected_text_with_line()
        text = text if text.strip() else page.editor.toPlainText()
        if text.strip():
            self.favorite_requested.emit(text)

    def _on_open_clicked(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, t("sql.open"), "", t("filter.sql"))
        if path:
            self.open_file(path)

    def save_current(self, save_as: bool = False) -> bool:
        """Save the current page to its file (asking for a name if needed)."""
        page = self.current_page()
        path = page.path
        if save_as or path is None:
            name, _ = QFileDialog.getSaveFileName(self, t("sql.save"), "query.sql",
                                                  t("filter.sql"))
            if not name:
                return False
            path = Path(name)
        try:
            path.write_text(page.editor.toPlainText(), encoding="utf-8")
        except OSError as exc:
            QMessageBox.critical(self, t("app.error"), str(exc))
            return False
        page.path = path
        page.editor.document().setModified(False)
        self._update_title(page)
        return True

    # ------------------------------------------------------------------ execution
    def run_all(self) -> None:
        """Execute every statement of the current editor (F5 / Ctrl+Return)."""
        page = self.current_page()
        text, line = page.editor.selected_text_with_line()
        if text.strip():
            self._run(page, text, line - 1)
        else:
            self._run(page, page.editor.toPlainText(), 0)

    def run_current(self) -> None:
        """Execute the selection, or the current line (Shift+F5)."""
        page = self.current_page()
        text, line = page.editor.selected_text_with_line()
        if not text.strip():
            text, line = page.editor.current_line_text()
        self._run(page, text, line - 1)

    def run_sql(self, sql: str) -> ScriptResult | None:
        """Execute SQL in the current page synchronously (smoke test, scripts)."""
        return self._run(self.current_page(), sql, 0, background=False)

    def is_running(self) -> bool:
        """True while a background query is executing."""
        return self._worker is not None

    def cancel(self) -> None:
        """Stop the running query (Stop button / Escape)."""
        if self._worker is not None:
            self._worker.cancel()
            self.stop_button.setEnabled(False)
            if self._running_page is not None:
                self._running_page.messages.setPlainText(t("sql.cancelling"))

    def _run(self, page: SqlPage, sql: str, line_offset: int,
             background: bool = True) -> ScriptResult | None:
        if self._worker is not None:
            return None
        if not self._db.is_open:
            QMessageBox.information(self, t("app.name"), t("msg.no_database"))
            return None
        statements = split_sql_statements(sql)
        if not statements:
            page.messages.setPlainText(t("sql.nothing_to_run"))
            return None
        if self._db.in_transaction and any(needs_no_transaction(s.sql) for s in statements):
            answer = QMessageBox.question(
                self, t("app.name"), t("msg.commit_first_sql"),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                | QMessageBox.StandardButton.Cancel,
            )
            if answer == QMessageBox.StandardButton.Cancel:
                return None
            if answer == QMessageBox.StandardButton.Yes:
                self._db.commit()
        page.editor.set_error_line(None)
        self.query_run.emit(sql)
        if background:
            self._start_worker(page, sql, line_offset, len(statements))
            return None
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            result = query.execute_script(self._db, sql, line_offset=line_offset)
        finally:
            QApplication.restoreOverrideCursor()
        self._show_result(page, result)
        self.executed.emit(result)
        return result

    # ------------------------------------------------------------------ background
    def _start_worker(self, page: SqlPage, sql: str, line_offset: int, count: int) -> None:
        worker = QueryWorker(self._db, sql, line_offset)
        self._worker, self._running_page = worker, page
        self._done_count, self._total_count = 0, count
        worker.statement_done.connect(self._on_statement_done)
        worker.script_done.connect(self._on_script_done)
        worker.finished.connect(worker.deleteLater)
        self._set_running(True)
        page.messages.setPlainText(t("sql.running"))
        worker.start()

    def _set_running(self, running: bool) -> None:
        for button in (self.run_button, self.run_line_button):
            button.setEnabled(not running)
        self.stop_button.setEnabled(running)
        self._stop_shortcut.setEnabled(running)
        self.progress.setVisible(running)
        if running:
            self._clock.start()
            self._tick.start()
            self._update_elapsed()
        else:
            self._tick.stop()
        self.running_changed.emit(running)

    def _update_elapsed(self) -> None:
        seconds = self._clock.elapsed() / 1000
        self.elapsed_label.setText(t("sql.elapsed", s=f"{seconds:.1f}",
                                     done=self._done_count, total=self._total_count))

    def _on_statement_done(self, _result) -> None:
        self._done_count += 1
        self._update_elapsed()

    def _on_script_done(self, result: ScriptResult) -> None:
        page, worker = self._running_page, self._worker
        cancelled = worker is not None and worker.cancel_requested
        self._worker, self._running_page = None, None
        self._set_running(False)
        self.elapsed_label.setText(t("sql.finished_in", s=f"{result.elapsed_ms / 1000:.2f}"))
        if page is not None and self.tabs.indexOf(page) >= 0:
            self._show_result(page, result)
            if cancelled and result.error is not None:
                page.editor.set_error_line(None)  # a cancel is not an error in the SQL
                page.messages.appendPlainText(t("sql.msg_cancelled"))
        self.executed.emit(result)

    def wait_for_worker(self, timeout_ms: int = 5000) -> None:
        """Block until a running worker thread ends (used when the window closes)."""
        worker = self._worker
        if worker is not None:
            worker.cancel()
            worker.wait(timeout_ms)

    def _show_result(self, page: SqlPage, script: ScriptResult) -> None:
        shown = script.last_with_rows
        if shown is not None:
            page.result_model.set_result(shown.columns, shown.rows)
            page.result_view.resizeColumnsToContents()
            for col in range(page.result_model.columnCount()):
                if page.result_view.columnWidth(col) > 300:
                    page.result_view.setColumnWidth(col, 300)
        elif script.error is None:
            page.result_model.clear()
        lines: list[str] = []
        error = script.error
        if error is not None:
            page.editor.set_error_line(error.statement.line)
            lines.append(t("sql.msg_error", error=error.error))
            lines.append(t("sql.msg_at_line", line=error.statement.line,
                           sql=_short(error.statement.sql)))
            done = len(script.results) - 1
            if done:
                lines.append(t("sql.msg_done_before_error", n=done))
        else:
            last = script.results[-1]
            if last.returns_rows:
                lines.append(t("sql.msg_rows", n=len(last.rows), ms=f"{last.elapsed_ms:.1f}"))
                if last.truncated:
                    lines.append(t("sql.msg_truncated", n=len(last.rows)))
            else:
                lines.append(t("sql.msg_ok", n=max(last.rows_affected, 0),
                               ms=f"{last.elapsed_ms:.1f}"))
            lines.append(t("sql.msg_at_line", line=last.statement.line,
                           sql=_short(last.statement.sql)))
            if len(script.results) > 1:
                lines.append(t("sql.msg_total", n=len(script.results),
                               ms=f"{script.elapsed_ms:.1f}"))
        page.messages.setPlainText("\n".join(lines))

    def _on_export_clicked(self) -> None:
        model = self.current_page().result_model
        if not model.columns:
            QMessageBox.information(self, t("app.name"), t("sql.no_result"))
            return
        self.export_result_requested.emit(model.columns, model.rows)


def _short(sql: str, limit: int = 200) -> str:
    one_line = " ".join(sql.split())
    return one_line if len(one_line) <= limit else one_line[:limit] + "…"
