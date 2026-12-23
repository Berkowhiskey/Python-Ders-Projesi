"""Find / Replace bar shown above an SQL editor (Ctrl+F, Ctrl+H, F3, Shift+F3, Esc)."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeyEvent, QKeySequence, QShortcut, QTextCursor
from PySide6.QtWidgets import (
    QCheckBox,
    QGridLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QToolButton,
    QWidget,
)

from app.core.text_tools import find_all, replace_all
from app.ui.i18n import t


def qt_position(text: str, index: int) -> int:
    """Convert a Python string index to a QTextDocument position (UTF-16 units)."""
    head = text[:index]
    if all(ord(c) <= 0xFFFF for c in head):
        return index
    return len(head.encode("utf-16-le")) // 2


class _FindLine(QLineEdit):
    def __init__(self, bar: FindBar) -> None:
        super().__init__()
        self._bar = bar

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            backward = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
            self._bar.find_next(backward=backward)
            return
        if event.key() == Qt.Key.Key_Escape:
            self._bar.close_bar()
            return
        super().keyPressEvent(event)


class FindBar(QWidget):
    """Incremental search with match highlighting, replace and replace-all."""

    def __init__(self, editor: QPlainTextEdit, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.editor = editor
        self.matches: list[tuple[int, int]] = []
        grid = QGridLayout(self)
        grid.setContentsMargins(2, 2, 2, 2)
        grid.setHorizontalSpacing(4)
        grid.setVerticalSpacing(2)
        self.find_edit = _FindLine(self)
        self.find_edit.setPlaceholderText(t("find.find"))
        self.find_edit.setClearButtonEnabled(True)
        self.prev_button = QPushButton("↑")
        self.next_button = QPushButton("↓")
        self.prev_button.setToolTip(t("find.prev") + " (Shift+F3)")
        self.next_button.setToolTip(t("find.next") + " (F3)")
        for button in (self.prev_button, self.next_button):
            button.setFixedWidth(32)
        self.case_check = QCheckBox(t("find.case"))
        self.case_check.setToolTip(t("find.case_tip"))
        self.word_check = QCheckBox(t("find.word"))
        self.count_label = QLabel()
        self.count_label.setMinimumWidth(90)
        close_button = QToolButton()
        close_button.setText("✕")
        close_button.setToolTip(t("find.close") + " (Esc)")
        close_button.setAutoRaise(True)
        self.replace_edit = _FindLine(self)
        self.replace_edit.setPlaceholderText(t("find.replace_with"))
        self.replace_button = QPushButton(t("find.replace"))
        self.replace_all_button = QPushButton(t("find.replace_all"))

        grid.addWidget(self.find_edit, 0, 0)
        grid.addWidget(self.prev_button, 0, 1)
        grid.addWidget(self.next_button, 0, 2)
        grid.addWidget(self.case_check, 0, 3)
        grid.addWidget(self.word_check, 0, 4)
        grid.addWidget(self.count_label, 0, 5)
        grid.addWidget(close_button, 0, 6)
        grid.addWidget(self.replace_edit, 1, 0)
        grid.addWidget(self.replace_button, 1, 1, 1, 2)
        grid.addWidget(self.replace_all_button, 1, 3, 1, 2)
        grid.setColumnStretch(0, 1)

        self.find_edit.textChanged.connect(self._on_search_changed)
        self.case_check.toggled.connect(self._on_search_changed)
        self.word_check.toggled.connect(self._on_search_changed)
        self.prev_button.clicked.connect(lambda: self.find_next(backward=True))
        self.next_button.clicked.connect(lambda: self.find_next())
        self.replace_button.clicked.connect(self.replace_current)
        self.replace_all_button.clicked.connect(self.replace_everything)
        close_button.clicked.connect(self.close_bar)
        editor.textChanged.connect(self._on_text_changed)
        escape = QShortcut(QKeySequence("Escape"), self, self.close_bar)
        escape.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self._set_replace_visible(False)
        self.hide()

    # ------------------------------------------------------------------ showing
    def _set_replace_visible(self, visible: bool) -> None:
        for widget in (self.replace_edit, self.replace_button, self.replace_all_button):
            widget.setVisible(visible)

    def show_bar(self, replace: bool = False) -> None:
        """Open the bar (Ctrl+F) or the bar with the replace row (Ctrl+H)."""
        selected = self.editor.textCursor().selectedText()
        if selected and "\u2029" not in selected:
            self.find_edit.setText(selected)
        self._set_replace_visible(replace)
        self.show()
        self.find_edit.setFocus()
        self.find_edit.selectAll()
        self._update_matches()

    def close_bar(self) -> None:
        """Hide the bar and remove the match highlighting."""
        self.hide()
        self.matches = []
        self.editor.set_search_matches([])
        self.editor.setFocus()

    # ------------------------------------------------------------------ searching
    def _options(self) -> tuple[str, bool, bool]:
        return self.find_edit.text(), self.case_check.isChecked(), self.word_check.isChecked()

    def _on_search_changed(self) -> None:
        self._update_matches()
        cursor = self.editor.textCursor()
        cursor.setPosition(cursor.selectionStart())
        self.editor.setTextCursor(cursor)
        if self.matches:
            self.find_next()

    def _on_text_changed(self) -> None:
        if not self.isHidden():
            self._update_matches()

    def _update_matches(self) -> None:
        needle, case, word = self._options()
        text = self.editor.toPlainText()
        self.matches = [(qt_position(text, s), qt_position(text, e))
                        for s, e in find_all(text, needle, case, word)]
        self.editor.set_search_matches(self.matches)
        self._update_count()

    def _update_count(self) -> None:
        if not self.find_edit.text():
            self.count_label.setText("")
            return
        if not self.matches:
            self.count_label.setText(t("find.none"))
            return
        cursor = self.editor.textCursor()
        span = (cursor.selectionStart(), cursor.selectionEnd())
        current = self.matches.index(span) + 1 if span in self.matches else 0
        self.count_label.setText(t("find.count", i=current or "–", n=len(self.matches)))

    def find_next(self, backward: bool = False) -> bool:
        """Select the next (or previous) match, wrapping around; False if none."""
        if not self.matches:
            self._update_matches()
        if not self.matches:
            return False
        cursor = self.editor.textCursor()
        if backward:
            before = [m for m in self.matches if m[1] <= cursor.selectionStart()]
            start, end = before[-1] if before else self.matches[-1]
        else:
            after = [m for m in self.matches if m[0] >= cursor.selectionEnd()]
            start, end = after[0] if after else self.matches[0]
        cursor.setPosition(start)
        cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
        self.editor.setTextCursor(cursor)
        self.editor.ensureCursorVisible()
        self._update_count()
        return True

    # ------------------------------------------------------------------ replacing
    def replace_current(self) -> None:
        """Replace the selected match and move to the next one."""
        cursor = self.editor.textCursor()
        if (cursor.selectionStart(), cursor.selectionEnd()) not in self.matches:
            self.find_next()
            return
        cursor.insertText(self.replace_edit.text())
        self._update_matches()
        self.find_next()

    def replace_everything(self) -> int:
        """Replace every match in one undoable step; returns the count."""
        needle, case, word = self._options()
        new_text, count = replace_all(self.editor.toPlainText(), needle,
                                      self.replace_edit.text(), case, word)
        if count:
            cursor = self.editor.textCursor()
            position = cursor.position()
            cursor.beginEditBlock()
            cursor.select(QTextCursor.SelectionType.Document)
            cursor.insertText(new_text)
            cursor.endEditBlock()
            cursor.setPosition(min(position, len(new_text)))
            self.editor.setTextCursor(cursor)
        self._update_matches()
        self.count_label.setText(t("find.replaced", n=count))
        return count
