"""Auto-completion popup for :class:`SqlEditor` (logic lives in app.core.completion)."""

from __future__ import annotations

from PySide6.QtCore import QModelIndex, QRect, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QIcon,
    QKeyEvent,
    QPainter,
    QPixmap,
    QStandardItem,
    QStandardItemModel,
)
from PySide6.QtWidgets import QCompleter, QPlainTextEdit

from app.core.completion import (
    KIND_COLUMN,
    KIND_FUNCTION,
    KIND_KEYWORD,
    KIND_TABLE,
    KIND_VIEW,
    Completion,
    get_completions,
)

INSERT_ROLE = Qt.ItemDataRole.UserRole + 1
MAX_ITEMS = 200
KIND_BADGES = {
    KIND_COLUMN: ("C", "#2a8a7a"), KIND_TABLE: ("T", "#3d6fb6"), KIND_VIEW: ("V", "#7b5aa6"),
    KIND_KEYWORD: ("K", "#c26a1b"), KIND_FUNCTION: ("F", "#9a7d0a"),
}
_icons: dict[str, QIcon] = {}


def kind_icon(kind: str) -> QIcon:
    """A small coloured letter badge for a suggestion kind."""
    if kind not in _icons:
        letter, color = KIND_BADGES.get(kind, ("?", "#777777"))
        pixmap = QPixmap(16, 16)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(QColor(color))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(1, 1, 14, 14, 3, 3)
        font = QFont()
        font.setPixelSize(10)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor("white"))
        painter.drawText(QRect(0, 0, 16, 16), Qt.AlignmentFlag.AlignCenter, letter)
        painter.end()
        _icons[kind] = QIcon(pixmap)
    return _icons[kind]


class SqlCompleter(QCompleter):
    """Shows suggestions while typing; Enter/Tab accept, Esc closes, Ctrl+Space forces."""

    def __init__(self, editor: QPlainTextEdit) -> None:
        super().__init__(editor)
        self._editor = editor
        self._model = QStandardItemModel(self)
        self.setModel(self._model)
        self.setWidget(editor)
        self.setCompletionMode(QCompleter.CompletionMode.UnfilteredPopupCompletion)
        self.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.setMaxVisibleItems(12)
        self.activated[QModelIndex].connect(self._insert)
        self.columns: dict[str, list[str]] = {}
        self.views: set[str] = set()
        self.enabled = True
        self._prefix = ""

    def set_schema(self, columns: dict[str, list[str]], views: set[str] | None = None) -> None:
        """Table/view names with their columns, used for suggestions."""
        self.columns = dict(columns)
        self.views = set(views or ())

    # ------------------------------------------------------------------ keys
    def handle_key_press(self, event: QKeyEvent) -> bool:
        """Called before the editor handles a key; True means the key was consumed."""
        popup = self.popup()
        if not popup.isVisible():
            return False
        key = event.key()
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Tab):
            index = popup.currentIndex()
            if not index.isValid():
                index = self._model.index(0, 0)
            popup.hide()
            self._insert(index)
            return True
        if key in (Qt.Key.Key_Escape, Qt.Key.Key_Backtab):
            popup.hide()
            return True
        return False

    def after_key_press(self, event: QKeyEvent) -> None:
        """Called after the editor handled a key: open, update or close the popup."""
        if not self.enabled:
            return
        forced = (event.key() == Qt.Key.Key_Space
                  and event.modifiers() & Qt.KeyboardModifier.ControlModifier)
        text = event.text()
        typing = bool(text) and (text.isalnum() or text in "_.$")
        deleting = event.key() == Qt.Key.Key_Backspace and self.popup().isVisible()
        if forced or typing or deleting:
            self.update_popup(min_prefix=0 if forced else 2)
        elif event.key() not in (Qt.Key.Key_Shift, Qt.Key.Key_Control, Qt.Key.Key_Alt,
                                 Qt.Key.Key_Up, Qt.Key.Key_Down):
            self.popup().hide()

    # ------------------------------------------------------------------ popup
    def completion_at_cursor(self, min_prefix: int = 2) -> Completion:
        """Suggestions for the word at the editor's cursor."""
        cursor = self._editor.textCursor()
        block_text = cursor.block().text()[: cursor.positionInBlock()]
        return get_completions(block_text, self._editor.toPlainText(), self.columns,
                               self.views, min_prefix=min_prefix)

    def update_popup(self, min_prefix: int = 2) -> None:
        """Refresh the suggestion list and show it under the cursor (or hide it)."""
        completion = self.completion_at_cursor(min_prefix)
        if completion.qualifier is None and len(completion.prefix) < min_prefix:
            self.popup().hide()
            return
        self._model.clear()
        for item in completion.items[:MAX_ITEMS]:
            row = QStandardItem(kind_icon(item.kind), item.text)
            row.setData(item.insert, INSERT_ROLE)
            row.setToolTip(item.kind)
            self._model.appendRow(row)
        if not completion.items:
            self.popup().hide()
            return
        self._prefix = completion.prefix
        popup = self.popup()
        popup.setCurrentIndex(self._model.index(0, 0))
        rect = self._editor.cursorRect()
        width = popup.sizeHintForColumn(0) + popup.verticalScrollBar().sizeHint().width() + 24
        rect.setWidth(max(220, width))
        self.complete(rect)

    def _insert(self, index: QModelIndex) -> None:
        if not index.isValid():
            return
        insert = index.data(INSERT_ROLE) or index.data()
        cursor = self._editor.textCursor()
        cursor.movePosition(cursor.MoveOperation.Left, cursor.MoveMode.KeepAnchor,
                            len(self._prefix))
        cursor.insertText(insert)
        self._editor.setTextCursor(cursor)
        self._prefix = ""
