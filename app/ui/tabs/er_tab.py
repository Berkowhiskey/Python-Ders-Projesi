"""ER Diagram tab: toolbar around :class:`ErDiagramView`, positions remembered per database."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.core.database import DatabaseManager
from app.core.er_model import ErModel, build_er_model
from app.ui.app_settings import settings
from app.ui.i18n import t
from app.ui.widgets.er_diagram import ErDiagramView


def _settings_key(path: Path) -> str:
    digest = hashlib.sha1(str(path).lower().encode("utf-8")).hexdigest()[:16]
    return f"erPositions/{digest}"


class ErTab(QWidget):
    """Shows the database as an entity-relationship diagram."""

    browse_requested = Signal(str)
    status_message = Signal(str)

    def __init__(self, db: DatabaseManager, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._db = db
        self._dirty = True
        self._built_for: Path | None = None
        layout = QVBoxLayout(self)
        bar = QHBoxLayout()
        self.refresh_button = QPushButton(t("er.refresh"))
        self.arrange_button = QPushButton(t("er.arrange"))
        self.fit_button = QPushButton(t("er.fit"))
        zoom_in = QPushButton("+")
        zoom_out = QPushButton("−")
        zoom_reset = QPushButton("100%")
        for button in (zoom_in, zoom_out, zoom_reset):
            button.setFixedWidth(46)
        zoom_in.setToolTip(t("er.zoom_in"))
        zoom_out.setToolTip(t("er.zoom_out"))
        self.types_check = QCheckBox(t("er.show_types"))
        self.types_check.setChecked(True)
        self.views_check = QCheckBox(t("er.show_views"))
        self.export_button = QPushButton(t("er.export"))
        self.refresh_button.clicked.connect(self.rebuild)
        self.arrange_button.clicked.connect(self._on_arrange_clicked)
        self.fit_button.clicked.connect(lambda: self._zoom_action(self.view.fit))
        zoom_in.clicked.connect(lambda: self._zoom_action(lambda: self.view.zoom(1.25)))
        zoom_out.clicked.connect(lambda: self._zoom_action(lambda: self.view.zoom(0.8)))
        zoom_reset.clicked.connect(lambda: self._zoom_action(self.view.reset_zoom))
        self.types_check.toggled.connect(self._on_option_toggled)
        self.views_check.toggled.connect(self._on_option_toggled)
        self.export_button.clicked.connect(self._on_export_clicked)
        for widget in (self.refresh_button, self.arrange_button, self.fit_button, zoom_in,
                       zoom_out, zoom_reset, self.types_check, self.views_check):
            bar.addWidget(widget)
        bar.addStretch()
        bar.addWidget(self.export_button)
        layout.addLayout(bar)
        self.view = ErDiagramView()
        self.view.table_activated.connect(self.browse_requested)
        layout.addWidget(self.view)
        self.info = QLabel()
        layout.addWidget(self.info)

    # ------------------------------------------------------------------ building
    def schema_changed(self) -> None:
        """Called on every schema change; rebuilds now if visible, otherwise later."""
        self._dirty = True
        if self.isVisible():
            self.rebuild()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self.ensure_built()

    def ensure_built(self) -> None:
        """Build the diagram if the schema changed since the last build."""
        if self._dirty:
            self.rebuild()

    def rebuild(self) -> None:
        """Re-read the schema and redraw (box positions are kept)."""
        self._dirty = False
        if self._built_for is not None and self._built_for != self._db.path:
            self.save_positions()
        positions = self.view.positions() if self._built_for == self._db.path else None
        first_build = self._built_for != self._db.path or not self.view.items_by_name
        if self._db.path is not None and positions is None:
            positions = self._load_positions(self._db.path)
        self.view.show_types = self.types_check.isChecked()
        try:
            model = build_er_model(self._db, self.views_check.isChecked()) \
                if self._db.is_open else None
        except sqlite3.Error as exc:
            self.status_message.emit(str(exc))
            model = None
        self._built_for = self._db.path
        if model is None:
            model = ErModel()
        self.view.set_model(model, positions)
        if first_build:
            self.view.fit()
        self._update_info()
        enabled = bool(model.tables)
        for widget in (self.arrange_button, self.fit_button, self.export_button):
            widget.setEnabled(enabled)

    def _update_info(self) -> None:
        model = self.view.model
        if not self._db.is_open:
            self.info.setText(t("status.no_db"))
            return
        self.info.setText(t("er.info", tables=len(model.tables), relations=len(model.relations),
                            zoom=self.view.zoom_percent()))

    def _zoom_action(self, action) -> None:
        action()
        self._update_info()

    def _on_arrange_clicked(self) -> None:
        self.view.auto_arrange()
        self._update_info()

    def _on_option_toggled(self, _checked: bool) -> None:
        self.rebuild()

    # ------------------------------------------------------------------ persistence
    def _load_positions(self, path: Path) -> dict[str, tuple[float, float]] | None:
        raw = settings().value(_settings_key(path))
        if not raw:
            return None
        try:
            data = json.loads(str(raw))
            return {str(k): (float(v[0]), float(v[1])) for k, v in data.items()}
        except (ValueError, TypeError, IndexError, AttributeError):
            return None

    def save_positions(self) -> None:
        """Remember the box positions of the database the diagram was built for."""
        if self._built_for is None or not self.view.items_by_name:
            return
        data = {k: [round(x, 1), round(y, 1)] for k, (x, y) in self.view.positions().items()}
        settings().setValue(_settings_key(self._built_for), json.dumps(data, ensure_ascii=False))

    # ------------------------------------------------------------------ export
    def _on_export_clicked(self) -> None:
        name = (self._db.path.stem if self._db.path else "diagram") + "_er.png"
        path, _ = QFileDialog.getSaveFileName(self, t("er.export"), name, t("filter.image"))
        if not path:
            return
        if self.view.export(path):
            self.status_message.emit(t("status.saved", path=path))
        else:
            QMessageBox.critical(self, t("app.error"), t("msg.export_failed"))
