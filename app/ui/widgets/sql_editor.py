"""SQL editor: syntax highlighting, line numbers, current-line and error highlighting."""

from __future__ import annotations

import re

from PySide6.QtCore import QRect, QSize, Qt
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

SQL_KEYWORDS = (
    "ABORT ACTION ADD AFTER ALL ALTER ALWAYS ANALYZE AND AS ASC ATTACH AUTOINCREMENT BEFORE "
    "BEGIN BETWEEN BY CASCADE CASE CAST CHECK COLLATE COLUMN COMMIT CONFLICT CONSTRAINT CREATE "
    "CROSS CURRENT CURRENT_DATE CURRENT_TIME CURRENT_TIMESTAMP DATABASE DEFAULT DEFERRABLE "
    "DEFERRED DELETE DESC DETACH DISTINCT DO DROP EACH ELSE END ESCAPE EXCEPT EXCLUDE EXCLUSIVE "
    "EXISTS EXPLAIN FAIL FILTER FIRST FOLLOWING FOR FOREIGN FROM FULL GENERATED GLOB GROUP "
    "GROUPS HAVING IF IGNORE IMMEDIATE IN INDEX INDEXED INITIALLY INNER INSERT INSTEAD "
    "INTERSECT INTO IS ISNULL JOIN KEY LAST LEFT LIKE LIMIT MATCH MATERIALIZED NATURAL NO NOT "
    "NOTHING NOTNULL NULL NULLS OF OFFSET ON OR ORDER OTHERS OUTER OVER PARTITION PLAN PRAGMA "
    "PRECEDING PRIMARY QUERY RAISE RANGE RECURSIVE REFERENCES REGEXP REINDEX RELEASE RENAME "
    "REPLACE RESTRICT RETURNING RIGHT ROLLBACK ROW ROWID ROWS SAVEPOINT SELECT SET STRICT TABLE "
    "TEMP TEMPORARY THEN TIES TO TRANSACTION TRIGGER UNBOUNDED UNION UNIQUE UPDATE USING VACUUM "
    "VALUES VIEW VIRTUAL WHEN WHERE WINDOW WITH WITHOUT"
).split()
SQL_TYPES = "INTEGER INT TEXT REAL BLOB NUMERIC VARCHAR CHAR BOOLEAN DATE DATETIME FLOAT DOUBLE"
SQL_FUNCTIONS = (
    "abs avg changes char coalesce count date datetime glob group_concat hex ifnull iif instr "
    "julianday last_insert_rowid length lower ltrim max min nullif printf quote random "
    "randomblob replace round rtrim sqlite_version strftime substr substring sum time "
    "total total_changes trim typeof unicode upper zeroblob json json_extract json_object "
    "json_array row_number rank dense_rank lag lead first_value last_value"
).split()

LIGHT_COLORS = {
    "keyword": "#0033b3", "type": "#7a3e9d", "function": "#00627a", "string": "#067d17",
    "number": "#1750eb", "comment": "#8c8c8c", "identifier": "#871094",
    "line_bg": "#f5f5f5", "line_fg": "#999999", "current_line": "#fffbe0", "error_line": "#ffd6d6",
}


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

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        font.setPointSize(11)
        self.setFont(font)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.setTabStopDistance(self.fontMetrics().horizontalAdvance(" ") * 4)
        self.colors = dict(LIGHT_COLORS)
        self.highlighter = SqlHighlighter(self.document(), self.colors)
        self._line_area = _LineNumberArea(self)
        self._error_line: int | None = None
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

    def _clear_error(self) -> None:
        if self._error_line is not None:
            self.set_error_line(None)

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

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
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
