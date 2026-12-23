"""Browse Data area (F31): several Browse panes side by side in one splitter."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from app.core.database import DatabaseManager
from app.ui.i18n import t
from app.ui.tabs.browse_tab import BrowseTab

MAX_PANES = 4


class BrowseArea(QWidget):
    """Holds the primary Browse pane plus up to three extra panes.

    The *active* pane is the one that last received keyboard focus; the main
    window sends Edit Cell / Plot / "browse table" requests to it.
    """

    pane_added = Signal(object)  # BrowseTab
    active_changed = Signal(object)  # BrowseTab

    def __init__(self, db: DatabaseManager, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._db = db
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        bar = QHBoxLayout()
        bar.setContentsMargins(6, 4, 6, 0)
        self.add_button = QPushButton("+ " + t("browse.new_pane"))
        self.add_button.setToolTip(t("browse.new_pane_tip"))
        self.orientation_button = QPushButton(t("browse.orientation"))
        self.orientation_button.setToolTip(t("browse.orientation_tip"))
        self.active_label = QLabel()
        self.active_label.setObjectName("hintLabel")
        self.add_button.clicked.connect(lambda: self.add_pane())
        self.orientation_button.clicked.connect(self.toggle_orientation)
        bar.addWidget(self.add_button)
        bar.addWidget(self.orientation_button)
        bar.addWidget(self.active_label)
        bar.addStretch()
        layout.addLayout(bar)
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setChildrenCollapsible(False)
        layout.addWidget(self.splitter, 1)
        self.primary = BrowseTab(db)
        self.splitter.addWidget(self.primary)
        self._active = self.primary
        QApplication.instance().focusChanged.connect(self._on_focus_changed)
        self._update_ui()

    # ------------------------------------------------------------------ panes
    def panes(self) -> list[BrowseTab]:
        """All panes, left to right."""
        return [self.splitter.widget(i) for i in range(self.splitter.count())]  # type: ignore

    def active_pane(self) -> BrowseTab:
        """The pane that last had the focus (the primary pane by default)."""
        return self._active

    def set_active(self, pane: BrowseTab) -> None:
        """Make ``pane`` the target of Edit Cell / Plot / browse requests."""
        if pane is not self._active and pane in self.panes():
            self._active = pane
            self._update_ui()
            self.active_changed.emit(pane)

    def add_pane(self, table: str | None = None) -> BrowseTab | None:
        """Open another pane next to the others (shows ``table`` or the next table)."""
        if len(self.panes()) >= MAX_PANES:
            return None
        pane = BrowseTab(self._db, closable=True)
        pane.close_requested.connect(lambda p=pane: self.close_pane(p))
        self.splitter.addWidget(pane)
        self.pane_added.emit(pane)
        pane.refresh_tables()
        combo = pane.table_combo
        if table and combo.findText(table) >= 0:
            pane.select_table(table)
        elif combo.count() > 1:  # a different table than the active pane, if possible
            current = combo.findText(self._active.current_table() or "")
            combo.setCurrentIndex((current + 1) % combo.count())
        sizes = [1] * self.splitter.count()
        self.splitter.setSizes([10_000 * s for s in sizes])
        self.set_active(pane)
        self._update_ui()
        return pane

    def close_pane(self, pane: BrowseTab) -> None:
        """Remove an extra pane (the primary pane always stays)."""
        if pane is self.primary or pane not in self.panes():
            return
        if self._active is pane:
            self._active = self.primary
            self.active_changed.emit(self.primary)
        pane.hide()
        pane.setParent(None)
        pane.deleteLater()
        self._update_ui()

    def toggle_orientation(self) -> None:
        """Switch between side by side and one above the other."""
        horizontal = self.splitter.orientation() == Qt.Orientation.Horizontal
        self.splitter.setOrientation(Qt.Orientation.Vertical if horizontal
                                     else Qt.Orientation.Horizontal)

    # ------------------------------------------------------------------ focus
    def _on_focus_changed(self, _old: QWidget | None, new: QWidget | None) -> None:
        widget = new
        while widget is not None:
            if isinstance(widget, BrowseTab) and widget in self.panes():
                self.set_active(widget)
                return
            widget = widget.parentWidget()

    def _update_ui(self) -> None:
        panes = self.panes()
        self.add_button.setEnabled(len(panes) < MAX_PANES)
        self.orientation_button.setVisible(len(panes) > 1)
        multi = len(panes) > 1
        for pane in panes:
            pane.setObjectName("activeBrowsePane" if multi and pane is self._active
                               else "browsePane")
            pane.style().unpolish(pane)
            pane.style().polish(pane)
        if multi:
            self.active_label.setText(t("browse.active_pane",
                                        n=panes.index(self._active) + 1, total=len(panes)))
        else:
            self.active_label.setText("")
