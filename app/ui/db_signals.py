"""Bridge DatabaseManager callbacks to Qt signals (debounced schema refresh)."""

from __future__ import annotations

from PySide6.QtCore import QObject, QTimer, Signal

from app.core.database import DatabaseManager


class DbSignals(QObject):
    """Qt-side view of the core listeners.

    ``schema_changed`` is debounced, so a batch of DDL statements (e.g. a dump
    import) refreshes every schema view only once.
    """

    log_entry = Signal(object)
    schema_changed = Signal()
    state_changed = Signal()
    _schema_dirty = Signal()

    def __init__(self, db: DatabaseManager, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(0)
        self._timer.timeout.connect(self.schema_changed)
        self._schema_dirty.connect(self._timer.start)
        db.add_log_listener(self.log_entry.emit)
        db.add_schema_listener(self._schema_dirty.emit)
        db.add_state_listener(self.state_changed.emit)
