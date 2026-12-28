"""Runs a long import/export with a progress dialog and a Cancel button."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import TYPE_CHECKING, TypeVar

from PySide6.QtCore import QEventLoop, Qt
from PySide6.QtWidgets import QApplication, QProgressDialog

from app.core.progress import OperationCancelled, ProgressCallback
from app.ui.i18n import t

if TYPE_CHECKING:
    from app.ui.main_window import MainWindow

T = TypeVar("T")
STEPS = 1000
SHOW_AFTER_MS = 400  # short operations finish without a flashing dialog
REFRESH_S = 0.05


def run_with_progress(window: MainWindow, label: str,
                      operation: Callable[[ProgressCallback], T]) -> T:
    """Call ``operation(progress)``; raises OperationCancelled if the user cancels.

    The operation stays in the UI thread (it owns the database); its progress reports keep
    the window alive. The window is marked busy, so nothing else uses the database.
    """
    dialog = QProgressDialog(label, t("progress.cancel"), 0, STEPS, window)
    dialog.setWindowTitle(t("app.name"))
    dialog.setWindowModality(Qt.WindowModality.WindowModal)
    dialog.setMinimumDuration(SHOW_AFTER_MS)
    dialog.setMinimumWidth(380)
    dialog.setAutoClose(False)
    dialog.setAutoReset(False)
    last = 0.0

    def report(done: int, total: int) -> None:
        nonlocal last
        now = time.monotonic()
        if now - last >= REFRESH_S:
            last = now
            dialog.setValue(min(STEPS - 1, done * STEPS // total) if total > 0 else 0)
            # Until the modal dialog is visible, clicks must not reach the main window.
            QApplication.processEvents(QEventLoop.ProcessEventsFlag.AllEvents
                                       if dialog.isVisible()
                                       else QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)
        if dialog.wasCanceled():
            raise OperationCancelled

    window.set_busy(True, label, lock_tabs=False)
    try:
        return operation(report)
    finally:
        dialog.close()
        dialog.deleteLater()
        window.set_busy(False)
