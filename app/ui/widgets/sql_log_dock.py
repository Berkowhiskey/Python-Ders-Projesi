"""SQL Log dock: every statement run by the user or the application, timestamped."""

from __future__ import annotations

from PySide6.QtGui import QFontDatabase, QTextCursor
from PySide6.QtWidgets import (
    QComboBox,
    QDockWidget,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.core.database import SOURCE_APP, SOURCE_USER, LogEntry
from app.ui.i18n import t

MAX_ENTRIES = 5000


class SqlLogDock(QDockWidget):
    """Shows log entries filtered by source (User / Application / All)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(t("dock.sql_log"), parent)
        self.setObjectName("SqlLogDock")
        self._entries: list[LogEntry] = []
        body = QWidget()
        layout = QVBoxLayout(body)
        top = QHBoxLayout()
        top.addWidget(QLabel(t("log.show")))
        self.source_combo = QComboBox()
        self.source_combo.addItem(t("log.user"), SOURCE_USER)
        self.source_combo.addItem(t("log.app"), SOURCE_APP)
        self.source_combo.addItem(t("log.all"), None)
        self.source_combo.currentIndexChanged.connect(self._rebuild)
        top.addWidget(self.source_combo)
        top.addStretch()
        clear = QPushButton(t("log.clear"))
        clear.clicked.connect(self._on_clear_clicked)
        top.addWidget(clear)
        layout.addLayout(top)
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self.text.setMaximumBlockCount(MAX_ENTRIES * 3)
        layout.addWidget(self.text)
        self.setWidget(body)

    def _source(self) -> str | None:
        return self.source_combo.currentData()

    @staticmethod
    def _format(entry: LogEntry) -> str:
        stamp = entry.timestamp.strftime("%H:%M:%S.%f")[:-3]
        source = "USER" if entry.source == SOURCE_USER else "APP "
        line = f"[{stamp}] {source}  {entry.sql}"
        if entry.error:
            line += f"\n    -- {t('log.error')}: {entry.error}"
        return line

    def add_entry(self, entry: LogEntry) -> None:
        """Append one entry (shown if it matches the current filter)."""
        self._entries.append(entry)
        if len(self._entries) > MAX_ENTRIES:
            del self._entries[: len(self._entries) - MAX_ENTRIES]
        source = self._source()
        if source is None or entry.source == source:
            self.text.appendPlainText(self._format(entry))
            self.text.moveCursor(QTextCursor.MoveOperation.End)

    def entries(self, source: str | None = None) -> list[LogEntry]:
        """Logged entries, optionally filtered by source."""
        return [e for e in self._entries if source is None or e.source == source]

    def _rebuild(self) -> None:
        self.text.setPlainText("\n".join(self._format(e) for e in self.entries(self._source())))
        self.text.moveCursor(QTextCursor.MoveOperation.End)

    def _on_clear_clicked(self) -> None:
        self._entries.clear()
        self.text.clear()
