"""Tools > Database Statistics dialog."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.core.formats import to_markdown
from app.core.stats import DbStats
from app.core.utils import human_size
from app.ui.i18n import format_int, format_percent, t


class _NumberItem(QTableWidgetItem):
    """Table item that sorts by its numeric value."""

    def __init__(self, value: int | None, text: str) -> None:
        super().__init__(text)
        self.value = -1 if value is None else value
        self.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

    def __lt__(self, other: QTableWidgetItem) -> bool:
        if isinstance(other, _NumberItem):
            return self.value < other.value
        return super().__lt__(other)


class StatsDialog(QDialog):
    """Shows :class:`DbStats`: summary on the left, per-table numbers on the right."""

    def __init__(self, stats: DbStats, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.stats = stats
        self.setWindowTitle(t("stats.title"))
        self.resize(900, 480)
        layout = QVBoxLayout(self)
        body = QHBoxLayout()
        summary = QGroupBox(t("stats.summary"))
        form = QFormLayout(summary)
        rows = [
            (t("stats.file"), stats.path),
            (t("stats.file_size"), human_size(stats.file_size)),
            (t("stats.pages"), t("stats.pages_value", count=stats.page_count,
                                 size=human_size(stats.page_size))),
            (t("stats.free_pages"), str(stats.freelist_count)),
            (t("stats.used"), human_size(stats.used_bytes)),
            (t("stats.objects"), t("stats.objects_value", tables=stats.table_count,
                                   views=stats.view_count, indexes=stats.index_count,
                                   triggers=stats.trigger_count)),
            (t("stats.total_rows"), format_int(stats.total_rows)),
            ("encoding", stats.encoding),
            ("journal_mode", stats.journal_mode),
            ("user_version", str(stats.user_version)),
            ("SQLite", stats.sqlite_version),
        ]
        for label, value in rows:
            text = QLabel(value)
            text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            text.setWordWrap(True)
            form.addRow(label, text)
        summary.setMaximumWidth(360)
        body.addWidget(summary)

        has_sizes = any(ts.size_bytes is not None for ts in stats.tables)
        headers = [t("stats.table"), t("stats.rows"), t("stats.share"), t("stats.columns"),
                   t("stats.indexes")] + ([t("stats.size")] if has_sizes else [])
        self.table = QTableWidget(len(stats.tables), len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        total = max(1, stats.total_rows)
        for row, ts in enumerate(stats.tables):
            self.table.setItem(row, 0, QTableWidgetItem(ts.name))
            self.table.setItem(row, 1, _NumberItem(ts.rows, format_int(ts.rows)))
            share = QProgressBar()
            share.setRange(0, 1000)
            share.setValue(round(ts.rows * 1000 / total))
            share.setFormat(format_percent(ts.rows * 100 / total))
            self.table.setCellWidget(row, 2, share)
            self.table.setItem(row, 2, _NumberItem(ts.rows, ""))
            self.table.setItem(row, 3, _NumberItem(ts.columns, str(ts.columns)))
            self.table.setItem(row, 4, _NumberItem(ts.indexes, str(ts.indexes)))
            if has_sizes:
                self.table.setItem(row, 5, _NumberItem(
                    ts.size_bytes, human_size(ts.size_bytes) if ts.size_bytes is not None else ""))
        self.table.setSortingEnabled(True)
        self.table.sortItems(1, Qt.SortOrder.DescendingOrder)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(2, 150)
        body.addWidget(self.table, 1)
        layout.addLayout(body)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        copy_button = QPushButton(t("stats.copy"))
        buttons.addButton(copy_button, QDialogButtonBox.ButtonRole.ActionRole)
        copy_button.clicked.connect(self.copy_markdown)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def markdown(self) -> str:
        """The per-table numbers as a Markdown table."""
        rows = [(ts.name, ts.rows, ts.columns, ts.indexes) for ts in self.stats.tables]
        columns = [t("stats.table"), t("stats.rows"), t("stats.columns"), t("stats.indexes")]
        return to_markdown(columns, rows)

    def copy_markdown(self) -> None:
        """Copy the table numbers to the clipboard."""
        QGuiApplication.clipboard().setText(self.markdown())
