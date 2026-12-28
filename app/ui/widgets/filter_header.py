"""Horizontal header with one filter line-edit under every column (Browse Data)."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QHeaderView, QLineEdit, QTableView

from app.ui.i18n import t


class FilterHeader(QHeaderView):
    """Shows a filter box below each column title; emits ``filters_changed`` (debounced)."""

    filters_changed = Signal(dict)  # {section index: text}
    sort_requested = Signal(int, bool)  # section, True = add to the sort (Shift+click)

    def __init__(self, view: QTableView) -> None:
        super().__init__(Qt.Orientation.Horizontal, view)
        self._editors: list[QLineEdit] = []
        self._shift_click = False
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(350)
        self._timer.timeout.connect(self._emit_filters)
        self.setSectionsClickable(True)
        self.setHighlightSections(True)
        self.setStretchLastSection(False)
        self.sectionClicked.connect(
            lambda section: self.sort_requested.emit(section, self._shift_click))
        self.sectionResized.connect(self._adjust_positions)
        self.sectionMoved.connect(self._adjust_positions)
        view.horizontalScrollBar().valueChanged.connect(self._adjust_positions)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        self._shift_click = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        super().mouseReleaseEvent(event)  # emits sectionClicked

    def set_filter_count(self, count: int) -> None:
        """Create ``count`` empty filter boxes (one per column)."""
        for editor in self._editors:
            editor.hide()  # deleteLater only runs in the event loop; hide right away
            editor.deleteLater()
        self._editors = []
        for _ in range(count):
            editor = QLineEdit(self)
            editor.setPlaceholderText(t("browse.filter_placeholder"))
            editor.setClearButtonEnabled(True)
            editor.setToolTip(t("browse.filter_tooltip"))
            editor.textChanged.connect(lambda _text: self._timer.start())
            editor.show()
            self._editors.append(editor)
        self.updateGeometries()
        self._adjust_positions()

    def filters(self) -> dict[int, str]:
        """Current non-empty filters by column index."""
        return {i: e.text() for i, e in enumerate(self._editors) if e.text().strip()}

    def set_filter_text(self, index: int, text: str) -> None:
        """Fill a filter box without triggering ``filters_changed``."""
        if 0 <= index < len(self._editors):
            editor = self._editors[index]
            editor.blockSignals(True)
            editor.setText(text)
            editor.blockSignals(False)

    def clear_filters(self) -> None:
        """Empty every filter box."""
        for editor in self._editors:
            editor.blockSignals(True)
            editor.clear()
            editor.blockSignals(False)
        self._emit_filters()

    def _emit_filters(self) -> None:
        self.filters_changed.emit(self.filters())

    def _filter_height(self) -> int:
        return self._editors[0].sizeHint().height() if self._editors else 0

    def sizeHint(self) -> QSize:  # noqa: N802
        size = super().sizeHint()
        size.setHeight(size.height() + self._filter_height())
        return size

    def updateGeometries(self) -> None:  # noqa: N802
        self.setViewportMargins(0, 0, 0, self._filter_height())
        super().updateGeometries()
        self._adjust_positions()

    def _adjust_positions(self, *_args) -> None:
        title_height = super().sizeHint().height()
        for index, editor in enumerate(self._editors):
            if self.isSectionHidden(index):
                editor.hide()
                continue
            editor.show()
            editor.move(self.sectionViewportPosition(index) + 1, title_height)
            editor.resize(self.sectionSize(index) - 2, self._filter_height())
