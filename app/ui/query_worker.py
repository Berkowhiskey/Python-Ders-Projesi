"""Background execution of SQL scripts (F24): the UI stays responsive, queries can be cancelled.

The worker only calls :func:`app.core.query.execute_script`, which takes the
DatabaseManager lock for every statement, and reports back through Qt signals
(queued to the UI thread). Cancelling calls ``DatabaseManager.interrupt()``.
"""

from __future__ import annotations

import logging

from PySide6.QtCore import QThread, Signal

from app.core import query
from app.core.database import DatabaseManager
from app.core.query import ScriptResult

log = logging.getLogger(__name__)


class QueryWorker(QThread):
    """Runs one SQL script in a separate thread."""

    statement_done = Signal(object)  # StatementResult, after each statement
    script_done = Signal(object)  # ScriptResult, when everything finished or failed

    def __init__(self, db: DatabaseManager, sql: str, line_offset: int = 0) -> None:
        super().__init__()
        self._db = db
        self._sql = sql
        self._line_offset = line_offset
        self.cancel_requested = False

    def run(self) -> None:
        try:
            result = query.execute_script(self._db, self._sql, line_offset=self._line_offset,
                                          on_result=self.statement_done.emit)
        except Exception:  # noqa: BLE001 - never let a worker thread die silently
            log.exception("background query failed")
            result = ScriptResult()
        self.script_done.emit(result)

    def cancel(self) -> None:
        """Ask SQLite to abort the running statement."""
        self.cancel_requested = True
        self._db.interrupt()
