"""Find / Replace bar of a Browse Data pane (Ctrl+F, Ctrl+H, F3, Shift+F3, Esc)."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeyEvent, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGridLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QToolButton,
    QWidget,
)

from app.ui.i18n import t


class _SearchLine(QLineEdit):
    """Enter searches forwards, Shift+Enter backwards."""

    submitted = Signal(bool)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.submitted.emit(bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier))
            return
        super().keyPressEvent(event)


class BrowseFindBar(QWidget):
    """Collects the search options; the pane does the searching."""

    find_requested = Signal(bool)  # backward
    replace_requested = Signal()
    replace_all_requested = Signal()
    closed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        grid = QGridLayout(self)
        grid.setContentsMargins(2, 2, 2, 2)
        grid.setHorizontalSpacing(4)
        grid.setVerticalSpacing(2)
        self.find_edit = _SearchLine()
        self.find_edit.setPlaceholderText(t("find.find"))
        self.find_edit.setClearButtonEnabled(True)
        self.column_combo = QComboBox()
        self.column_combo.setToolTip(t("bfind.column_tip"))
        self.prev_button = QPushButton("↑")
        self.next_button = QPushButton("↓")
        self.prev_button.setToolTip(t("find.prev") + " (Shift+F3)")
        self.next_button.setToolTip(t("find.next") + " (F3)")
        for button in (self.prev_button, self.next_button):
            button.setFixedWidth(32)
        self.case_check = QCheckBox(t("find.case"))
        self.case_check.setToolTip(t("find.case_tip"))
        self.message = QLabel()
        self.message.setMinimumWidth(90)
        close_button = QToolButton()
        close_button.setText("✕")
        close_button.setToolTip(t("find.close") + " (Esc)")
        close_button.setAutoRaise(True)
        self.replace_edit = _SearchLine()
        self.replace_edit.setPlaceholderText(t("find.replace_with"))
        self.replace_button = QPushButton(t("find.replace"))
        self.replace_all_button = QPushButton(t("find.replace_all"))
        for column, widget in enumerate((self.find_edit, self.column_combo, self.prev_button,
                                         self.next_button, self.case_check, self.message,
                                         close_button)):
            grid.addWidget(widget, 0, column)
        grid.addWidget(self.replace_edit, 1, 0)
        grid.addWidget(self.replace_button, 1, 1)
        grid.addWidget(self.replace_all_button, 1, 2, 1, 3)
        grid.setColumnStretch(0, 1)

        for edit in (self.find_edit, self.replace_edit):
            edit.submitted.connect(self.find_requested)
        self.find_edit.textChanged.connect(self._update_buttons)
        self.prev_button.clicked.connect(lambda: self.find_requested.emit(True))
        self.next_button.clicked.connect(lambda: self.find_requested.emit(False))
        self.replace_button.clicked.connect(lambda: self.replace_requested.emit())
        self.replace_all_button.clicked.connect(lambda: self.replace_all_requested.emit())
        close_button.clicked.connect(self.close_bar)
        escape = QShortcut(QKeySequence("Escape"), self, self.close_bar)
        escape.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self._editable = False
        self.set_columns([], False)
        self.hide()

    def set_columns(self, names: list[str], editable: bool) -> None:
        """Offer the columns of the current table, keeping the chosen one if it exists."""
        chosen = self.column_combo.currentText() if self.column_combo.currentIndex() > 0 else ""
        self.column_combo.clear()
        self.column_combo.addItem(t("bfind.all_columns"))
        self.column_combo.addItems(names)
        if chosen in names:
            self.column_combo.setCurrentIndex(names.index(chosen) + 1)
        self._editable = editable
        self.message.setText("")
        self._update_buttons()

    def show_bar(self, replace: bool = False) -> None:
        """Open the bar (Ctrl+F), with the replace row for Ctrl+H."""
        for widget in (self.replace_edit, self.replace_button, self.replace_all_button):
            widget.setVisible(replace)
        self.show()
        self.find_edit.setFocus()
        self.find_edit.selectAll()

    def close_bar(self) -> None:
        """Hide the bar."""
        self.hide()
        self.closed.emit()

    def column(self) -> int | None:
        """Chosen column number, or None for all columns."""
        index = self.column_combo.currentIndex()
        return index - 1 if index > 0 else None

    def _update_buttons(self, *_args) -> None:
        self.message.setText("")
        has_text = bool(self.find_edit.text())
        self.prev_button.setEnabled(has_text)
        self.next_button.setEnabled(has_text)
        self.replace_button.setEnabled(has_text and self._editable)
        self.replace_all_button.setEnabled(has_text and self._editable)
