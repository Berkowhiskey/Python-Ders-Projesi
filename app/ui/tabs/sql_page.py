"""One page of the Execute SQL tab: editor, result grid and message pane."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFontDatabase, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QPlainTextEdit,
    QSplitter,
    QTableView,
    QTabWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.core.query import PLAN_INDEX, PLAN_SCAN, PLAN_TEMP, PlanNode, ScriptResult
from app.ui import preferences
from app.ui.i18n import t
from app.ui.models.query_result_model import QueryResultModel
from app.ui.widgets.find_bar import FindBar
from app.ui.widgets.grid_copy import copy_as_tsv, install_copy_menu
from app.ui.widgets.sql_editor import SqlEditor


class SqlPage(QWidget):
    """One SQL editor with its own result grid and messages."""

    title_changed = Signal()

    def __init__(self, number: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.number = number
        self.path: Path | None = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        splitter = QSplitter(Qt.Orientation.Vertical)
        self.editor = SqlEditor()
        self.editor.document().modificationChanged.connect(lambda _m: self.title_changed.emit())
        self.find_bar = FindBar(self.editor)
        self.editor.find_requested.connect(self.find_bar.show_bar)
        editor_box = QWidget()
        box_layout = QVBoxLayout(editor_box)
        box_layout.setContentsMargins(0, 0, 0, 0)
        box_layout.setSpacing(0)
        box_layout.addWidget(self.find_bar)
        box_layout.addWidget(self.editor)
        self.result_model = QueryResultModel(self, preferences.current().null_text)
        self.result_view = QTableView()
        self.result_view.setModel(self.result_model)
        self.result_view.verticalHeader().setDefaultSectionSize(24)
        install_copy_menu(self.result_view, lambda: "query_result")
        copy = QShortcut(QKeySequence.StandardKey.Copy, self.result_view,
                         lambda: copy_as_tsv(self.result_view))
        copy.setContext(Qt.ShortcutContext.WidgetShortcut)
        self.messages = QPlainTextEdit()
        self.messages.setReadOnly(True)
        self.messages.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self.messages.setMaximumHeight(140)
        splitter.addWidget(editor_box)
        self.plan_tree = QTreeWidget()
        self.plan_tree.setHeaderLabels([t("plan.detail"), t("plan.note")])
        self.plan_tree.setColumnWidth(0, 520)
        self.result_tabs = QTabWidget()
        self.result_tabs.setDocumentMode(True)
        self.result_tabs.addTab(self.result_view, t("sql.result"))
        self.result_tabs.addTab(self.plan_tree, t("plan.title"))
        splitter.addWidget(self.result_tabs)
        splitter.addWidget(self.messages)
        splitter.setSizes([260, 300, 100])
        layout.addWidget(splitter)
        context = Qt.ShortcutContext.WidgetWithChildrenShortcut
        for keys, slot in (("Ctrl+F", lambda: self.find_bar.show_bar(False)),
                           ("Ctrl+H", lambda: self.find_bar.show_bar(True)),
                           ("F3", lambda: self._find_again(False)),
                           ("Shift+F3", lambda: self._find_again(True)),
                           ("Ctrl+Shift+F", self.editor.format_sql)):
            QShortcut(QKeySequence(keys), self, slot).setContext(context)

    def save_to(self, path: Path) -> str | None:
        """Write the editor text to ``path``; returns an error message or None."""
        try:
            path.write_text(self.editor.toPlainText(), encoding="utf-8")
        except OSError as exc:
            return str(exc)
        self.path = path
        self.editor.document().setModified(False)
        return None

    def show_result(self, script: ScriptResult) -> None:
        """Show the last result set and a summary (or the error) in the message pane."""
        if not script.results:
            self.messages.setPlainText(t("sql.nothing_to_run"))
            return
        shown = script.last_with_rows
        if shown is not None:
            self.result_tabs.setCurrentWidget(self.result_view)
            self.result_model.set_result(shown.columns, shown.rows)
            self.result_view.resizeColumnsToContents()
            for col in range(self.result_model.columnCount()):
                if self.result_view.columnWidth(col) > 300:
                    self.result_view.setColumnWidth(col, 300)
        elif script.error is None:
            self.result_model.clear()
        lines: list[str] = []
        error = script.error
        if error is not None:
            self.editor.set_error_line(error.statement.line)
            lines.append(t("sql.msg_error", error=error.error))
            lines.append(t("sql.msg_at_line", line=error.statement.line,
                           sql=short_sql(error.statement.sql)))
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
                           sql=short_sql(last.statement.sql)))
            if len(script.results) > 1:
                lines.append(t("sql.msg_total", n=len(script.results),
                               ms=f"{script.elapsed_ms:.1f}"))
        self.messages.setPlainText("\n".join(lines))

    def show_plan(self, roots: list[PlanNode]) -> None:
        """Fill the Query Plan tab and bring it to the front."""
        self.plan_tree.clear()
        notes = {PLAN_SCAN: ("plan.scan", "#c0392b"), PLAN_INDEX: ("plan.index", "#1e8449"),
                 PLAN_TEMP: ("plan.temp", "#b9770e")}

        def add(nodes: list[PlanNode], parent: QTreeWidgetItem | None) -> None:
            for node in nodes:
                note = notes.get(node.kind)
                item = QTreeWidgetItem([node.detail, t(note[0]) if note else ""])
                if note:
                    item.setForeground(1, QBrush(QColor(note[1])))
                if parent is None:
                    self.plan_tree.addTopLevelItem(item)
                else:
                    parent.addChild(item)
                add(node.children, item)

        add(roots, None)
        self.plan_tree.expandAll()
        self.result_tabs.setCurrentWidget(self.plan_tree)

    def _find_again(self, backward: bool) -> None:
        if self.find_bar.isHidden() or not self.find_bar.find_edit.text():
            self.find_bar.show_bar(False)
        else:
            self.find_bar.find_next(backward=backward)

    def title(self) -> str:
        """Tab caption (file name or 'SQL n'), with '*' when modified."""
        name = self.path.name if self.path else f"SQL {self.number}"
        return name + ("*" if self.editor.document().isModified() else "")

    def is_modified(self) -> bool:
        """True if there is unsaved, non-empty text."""
        return self.editor.document().isModified() and bool(self.editor.toPlainText().strip())


def short_sql(sql: str, limit: int = 200) -> str:
    """One-line, shortened SQL for messages."""
    one_line = " ".join(sql.split())
    return one_line if len(one_line) <= limit else one_line[:limit] + "…"
