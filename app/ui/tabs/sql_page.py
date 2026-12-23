"""One page of the Execute SQL tab: editor, result grid and message pane."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QPlainTextEdit, QSplitter, QTableView, QVBoxLayout, QWidget

from app.ui.models.query_result_model import QueryResultModel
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
        self.result_model = QueryResultModel(self)
        self.result_view = QTableView()
        self.result_view.setModel(self.result_model)
        self.result_view.verticalHeader().setDefaultSectionSize(24)
        self.messages = QPlainTextEdit()
        self.messages.setReadOnly(True)
        self.messages.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self.messages.setMaximumHeight(140)
        splitter.addWidget(self.editor)
        splitter.addWidget(self.result_view)
        splitter.addWidget(self.messages)
        splitter.setSizes([260, 300, 100])
        layout.addWidget(splitter)

    def title(self) -> str:
        """Tab caption (file name or 'SQL n'), with '*' when modified."""
        name = self.path.name if self.path else f"SQL {self.number}"
        return name + ("*" if self.editor.document().isModified() else "")

    def is_modified(self) -> bool:
        """True if there is unsaved, non-empty text."""
        return self.editor.document().isModified() and bool(self.editor.toPlainText().strip())
