"""One page of the Execute SQL tab: editor, result grid and message pane."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFontDatabase, QKeySequence, QShortcut
from PySide6.QtWidgets import QPlainTextEdit, QSplitter, QTableView, QVBoxLayout, QWidget

from app.ui.models.query_result_model import QueryResultModel
from app.ui.widgets.find_bar import FindBar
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
        self.result_model = QueryResultModel(self)
        self.result_view = QTableView()
        self.result_view.setModel(self.result_model)
        self.result_view.verticalHeader().setDefaultSectionSize(24)
        self.messages = QPlainTextEdit()
        self.messages.setReadOnly(True)
        self.messages.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self.messages.setMaximumHeight(140)
        splitter.addWidget(editor_box)
        splitter.addWidget(self.result_view)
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
