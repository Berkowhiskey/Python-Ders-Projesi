"""SQL editor: syntax highlighting, line numbers, current-line and error highlighting."""

from __future__ import annotations

import re

from PySide6.QtCore import QRect, QSize, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontDatabase,
    QKeyEvent,
    QPainter,
    QSyntaxHighlighter,
    QTextCharFormat,
    QTextCursor,
    QTextFormat,
)
from PySide6.QtWidgets import QPlainTextEdit, QTextEdit, QWidget

from app.core.completion import SQL_FUNCTIONS, SQL_KEYWORDS, SQL_TYPES
from app.core.text_tools import format_sql, toggle_comment
from app.ui import preferences
from app.ui.i18n import t
from app.ui.theme import LIGHT_EDITOR_COLORS, editor_colors
from app.ui.widgets.sql_completer import SqlCompleter

LIGHT_COLORS = LIGHT_EDITOR_COLORS


class SqlHighlighter(QSyntaxHighlighter):
    """Highlights keywords, types, functions, strings, numbers and comments."""

    def __init__(self, document, colors: dict[str, str] | None = None) -> None:
        super().__init__(document)
        self.set_colors(colors or LIGHT_COLORS)

    def set_colors(self, colors: dict[str, str]) -> None:
        """Change the colour scheme (used by themes) and re-highlight."""
        self._colors = colors

        def fmt(name: str, bold: bool = False, italic: bool = False) -> QTextCharFormat:
            f = QTextCharFormat()
            f.setForeground(QColor(colors[name]))
            if bold:
                f.setFontWeight(QFont.Weight.Bold)
            f.setFontItalic(italic)
            return f

        words = "|".join(SQL_KEYWORDS)
        self._rules = [
            (re.compile(rf"\b(?:{words})\b", re.IGNORECASE), fmt("keyword", bold=True)),
            (re.compile(rf"\b(?:{'|'.join(SQL_TYPES.split())})\b", re.IGNORECASE), fmt("type")),
            (re.compile(rf"\b(?:{'|'.join(SQL_FUNCTIONS)})(?=\s*\()", re.IGNORECASE),
             fmt("function")),
            (re.compile(r"\b\d+(\.\d+)?([eE][+-]?\d+)?\b"), fmt("number")),
            (re.compile(r'"(?:[^"]|"")*"|`[^`]*`|\[[^\]]*\]'), fmt("identifier")),
            (re.compile(r"'(?:[^']|'')*'"), fmt("string")),
            (re.compile(r"--[^\n]*"), fmt("comment", italic=True)),
        ]
        self._comment_format = fmt("comment", italic=True)
        self.rehighlight()

    def highlightBlock(self, text: str) -> None:  # noqa: N802
        for pattern, form in self._rules:
            for match in pattern.finditer(text):
                self.setFormat(match.start(), match.end() - match.start(), form)
        # Multi-line /* ... */ comments (block state 1 = inside a comment).
        self.setCurrentBlockState(0)
        if self.previousBlockState() == 1:
            start, search_from = 0, 0
        else:
            start = text.find("/*")
            search_from = start + 2
        while start >= 0:
            end = text.find("*/", search_from)
            if end == -1:
                self.setCurrentBlockState(1)
                length = len(text) - start
            else:
                length = end - start + 2
            self.setFormat(start, length, self._comment_format)
            start = text.find("/*", start + length)
            search_from = start + 2


class _LineNumberArea(QWidget):
    def __init__(self, editor: SqlEditor) -> None:
        super().__init__(editor)
        self._editor = editor

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(self._editor.line_number_width(), 0)

    def paintEvent(self, event) -> None:  # noqa: N802
        self._editor.paint_line_numbers(event)


class SqlEditor(QPlainTextEdit):
    """Plain-text SQL editor with line numbers."""

    find_requested = Signal(bool)  # True = with the replace row
    MAX_MATCH_HIGHLIGHTS = 2000

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        font.setPointSize(preferences.current().editor_font_size)
        self.setFont(font)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.setTabStopDistance(self.fontMetrics().horizontalAdvance(" ") * 4)
        self.colors = editor_colors()
        self.highlighter = SqlHighlighter(self.document(), self.colors)
        self._line_area = _LineNumberArea(self)
        self.completer = SqlCompleter(self)
        self._error_line: int | None = None
        self._matches: list[tuple[int, int]] = []
        self.blockCountChanged.connect(self._update_margins)
        self.updateRequest.connect(self._update_line_area)
        self.cursorPositionChanged.connect(self._refresh_selections)
        self.textChanged.connect(self._clear_error)
        self._update_margins()
        self._refresh_selections()

    # ------------------------------------------------------------------ line numbers
    def line_number_width(self) -> int:
        """Width of the line-number gutter in pixels."""
        digits = max(3, len(str(self.blockCount())))
        return 10 + self.fontMetrics().horizontalAdvance("9") * digits

    def _update_margins(self, _count: int = 0) -> None:
        self.setViewportMargins(self.line_number_width(), 0, 0, 0)

    def _update_line_area(self, rect: QRect, dy: int) -> None:
        if dy:
            self._line_area.scroll(0, dy)
        else:
            self._line_area.update(0, rect.y(), self._line_area.width(), rect.height())
        if rect.contains(self.viewport().rect()):
            self._update_margins()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        cr = self.contentsRect()
        self._line_area.setGeometry(QRect(cr.left(), cr.top(), self.line_number_width(),
                                          cr.height()))

    def paint_line_numbers(self, event) -> None:
        """Paint the gutter (called by the line-number widget)."""
        painter = QPainter(self._line_area)
        painter.fillRect(event.rect(), QColor(self.colors["line_bg"]))
        painter.setPen(QColor(self.colors["line_fg"]))
        block = self.firstVisibleBlock()
        number = block.blockNumber()
        top = round(self.blockBoundingGeometry(block).translated(self.contentOffset()).top())
        bottom = top + round(self.blockBoundingRect(block).height())
        height = self.fontMetrics().height()
        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                painter.drawText(0, top, self._line_area.width() - 5, height,
                                 Qt.AlignmentFlag.AlignRight, str(number + 1))
            block = block.next()
            top = bottom
            bottom = top + round(self.blockBoundingRect(block).height())
            number += 1

    # ------------------------------------------------------------------ highlighting
    def _refresh_selections(self) -> None:
        selections = []
        current = QTextEdit.ExtraSelection()
        current.format.setBackground(QColor(self.colors["current_line"]))
        current.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
        current.cursor = self.textCursor()
        current.cursor.clearSelection()
        selections.append(current)
        match_color = QColor(self.colors.get("match", "#ffe58a"))
        for start, end in self._matches[: self.MAX_MATCH_HIGHLIGHTS]:
            match = QTextEdit.ExtraSelection()
            match.format.setBackground(match_color)
            match.cursor = QTextCursor(self.document())
            match.cursor.setPosition(start)
            match.cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
            selections.append(match)
        if self._error_line is not None:
            block = self.document().findBlockByNumber(self._error_line - 1)
            if block.isValid():
                err = QTextEdit.ExtraSelection()
                err.format.setBackground(QColor(self.colors["error_line"]))
                err.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
                err.cursor = QTextCursor(block)
                selections.append(err)
        self.setExtraSelections(selections)

    def set_error_line(self, line: int | None) -> None:
        """Mark a (1-based) line as erroneous; None clears the mark."""
        self._error_line = line
        self._refresh_selections()

    def set_search_matches(self, spans: list[tuple[int, int]]) -> None:
        """Highlight find results (document positions)."""
        self._matches = list(spans)
        self._refresh_selections()

    def _clear_error(self) -> None:
        if self._error_line is not None:
            self.set_error_line(None)

    def set_font_size(self, size: int) -> None:
        """Change the editor font size (Preferences)."""
        font = self.font()
        font.setPointSize(size)
        self.setFont(font)
        self.setTabStopDistance(self.fontMetrics().horizontalAdvance(" ") * 4)
        self._update_margins()

    def set_colors(self, colors: dict[str, str]) -> None:
        """Apply an editor colour scheme."""
        self.colors = dict(colors)
        self.highlighter.set_colors(self.colors)
        self._refresh_selections()
        self._line_area.update()

    # ------------------------------------------------------------------ helpers
    def current_line_text(self) -> tuple[str, int]:
        """Text of the line under the cursor and its 1-based number."""
        block = self.textCursor().block()
        return block.text(), block.blockNumber() + 1

    def selected_text_with_line(self) -> tuple[str, int]:
        """Selected text (with real newlines) and the line where the selection starts."""
        cursor = self.textCursor()
        if not cursor.hasSelection():
            return "", 0
        text = cursor.selectedText().replace("\u2029", "\n")
        start_block = self.document().findBlock(cursor.selectionStart())
        return text, start_block.blockNumber() + 1

    # ------------------------------------------------------------------ editing tools
    def _selected_block_range(self) -> QTextCursor:
        cursor = self.textCursor()
        start = self.document().findBlock(cursor.selectionStart())
        end = self.document().findBlock(cursor.selectionEnd())
        if cursor.hasSelection() and end.position() == cursor.selectionEnd() and \
                end.blockNumber() > start.blockNumber():
            end = end.previous()  # selection ends at the start of a line: exclude it
        block_cursor = QTextCursor(self.document())
        block_cursor.setPosition(start.position())
        block_cursor.setPosition(end.position() + len(end.text()), QTextCursor.MoveMode.KeepAnchor)
        return block_cursor

    def toggle_comment(self) -> None:
        """Comment / uncomment the selected lines (Ctrl+/)."""
        cursor = self._selected_block_range()
        lines = cursor.selectedText().split("\u2029")
        new_lines = toggle_comment(lines)
        if new_lines == lines:
            return
        start = cursor.selectionStart()
        new_text = "\n".join(new_lines)
        cursor.beginEditBlock()
        cursor.insertText(new_text)
        cursor.endEditBlock()
        cursor.setPosition(start)
        cursor.setPosition(start + len(new_text), QTextCursor.MoveMode.KeepAnchor)
        self.setTextCursor(cursor)

    def format_sql(self) -> None:
        """Re-format the selection, or the whole text (Ctrl+Shift+F); undo restores it."""
        cursor = self.textCursor()
        if not cursor.hasSelection():
            cursor.select(QTextCursor.SelectionType.Document)
        original = cursor.selectedText().replace("\u2029", "\n")
        formatted = format_sql(original)
        if not formatted or formatted == original:
            return
        cursor.beginEditBlock()
        cursor.insertText(formatted)
        cursor.endEditBlock()
        self.setTextCursor(cursor)

    def contextMenuEvent(self, event) -> None:  # noqa: N802
        menu = self.createStandardContextMenu()
        menu.addSeparator()
        menu.addAction(t("edit.find") + "\tCtrl+F", lambda: self.find_requested.emit(False))
        menu.addAction(t("edit.replace") + "\tCtrl+H", lambda: self.find_requested.emit(True))
        menu.addAction(t("edit.comment") + "\tCtrl+/", self.toggle_comment)
        menu.addAction(t("edit.format") + "\tCtrl+Shift+F", self.format_sql)
        menu.exec(event.globalPos())

    def set_schema(self, columns: dict[str, list[str]], views: set[str] | None = None) -> None:
        """Names offered by auto-completion (tables/views and their columns)."""
        self.completer.set_schema(columns, views)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if self.completer.handle_key_press(event):
            return
        ctrl = event.modifiers() & Qt.KeyboardModifier.ControlModifier
        if event.key() == Qt.Key.Key_Space and ctrl:
            self.completer.update_popup(min_prefix=0)
            return
        if event.key() == Qt.Key.Key_Slash and ctrl:  # also Ctrl+Shift+7 on Turkish keyboards
            self.toggle_comment()
            return
        self._edit_key(event)
        self.completer.after_key_press(event)

    def _edit_key(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Tab and not self.textCursor().hasSelection():
            self.insertPlainText("    ")
            return
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and \
                event.modifiers() == Qt.KeyboardModifier.NoModifier:
            indent = re.match(r"\s*", self.textCursor().block().text()).group()
            super().keyPressEvent(event)
            if indent:
                self.insertPlainText(indent)
            return
        super().keyPressEvent(event)
