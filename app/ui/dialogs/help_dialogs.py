"""Help menu dialogs: keyboard shortcut list (F1) and About."""

from __future__ import annotations

import platform
import sqlite3

from PySide6 import __version__ as pyside_version
from PySide6.QtCore import Qt, qVersion
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHeaderView,
    QLabel,
    QLineEdit,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app import APP_NAME, TEAM_MEMBERS, __version__
from app.core.utils import fold_text
from app.ui.i18n import t

# (section key, shortcut, description key)
SHORTCUTS: list[tuple[str, str, str]] = [
    ("keys.general", "Ctrl+N", "act.new"),
    ("keys.general", "Ctrl+O", "act.open"),
    ("keys.general", "Ctrl+W / Ctrl+F4", "act.close"),
    ("keys.general", "Ctrl+S", "act.write"),
    ("keys.general", "Ctrl+B", "act.backup"),
    ("keys.general", "Ctrl+Q", "act.quit"),
    ("keys.general", "Ctrl+1 … Ctrl+5", "keys.switch_tab"),
    ("keys.general", "F1", "act.shortcuts"),
    ("keys.browse", "F5", "keys.refresh"),
    ("keys.browse", "Ctrl+C", "grid.copy"),
    ("keys.browse", "keys.shift_click", "keys.sort_more"),
    ("keys.browse", "Ctrl+F", "edit.find"),
    ("keys.browse", "Ctrl+H", "edit.replace"),
    ("keys.browse", "F3 / Shift+F3", "keys.find_next"),
    ("keys.browse", "Ctrl+Return", "keys.apply_cell"),
    ("keys.sql", "F5 / Ctrl+Return / Ctrl+R", "sql.run_all"),
    ("keys.sql", "Shift+F5", "sql.run_current"),
    ("keys.sql", "Esc", "sql.stop_tip"),
    ("keys.sql", "Ctrl+E", "plan.button"),
    ("keys.sql", "Ctrl+T", "sql.new_tab"),
    ("keys.sql", "Ctrl+Shift+T", "sql.open"),
    ("keys.sql", "Ctrl+Space", "keys.complete"),
    ("keys.sql", "Ctrl+F", "edit.find"),
    ("keys.sql", "Ctrl+H", "edit.replace"),
    ("keys.sql", "F3 / Shift+F3", "keys.find_next"),
    ("keys.sql", "Ctrl+/", "edit.comment"),
    ("keys.sql", "Ctrl+Shift+F", "edit.format"),
    ("keys.sql", "Tab", "keys.indent"),
    ("keys.er", "keys.ctrl_wheel", "keys.zoom"),
    ("keys.er", "keys.double_click", "keys.er_browse"),
]


class ShortcutsDialog(QDialog):
    """Searchable list of keyboard shortcuts grouped by area."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("act.shortcuts"))
        self.resize(620, 560)
        layout = QVBoxLayout(self)
        self.search = QLineEdit()
        self.search.setPlaceholderText(t("keys.search"))
        self.search.setClearButtonEnabled(True)
        layout.addWidget(self.search)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels([t("keys.shortcut"), t("keys.action")])
        self.tree.setRootIsDecorated(False)
        self.tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(self.tree)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.search.textChanged.connect(self.refresh)
        self.refresh()

    def refresh(self) -> None:
        """Fill the list, keeping only entries that match the search text."""
        needle = fold_text(self.search.text().strip())
        self.tree.clear()
        current = None
        for section, keys, description in SHORTCUTS:
            text = _plain(t(description))
            keys = t(keys) if keys.startswith("keys.") else keys
            if needle and needle not in fold_text(text) and needle not in fold_text(keys):
                continue
            if section != current:
                header = QTreeWidgetItem([t(section), ""])
                font = header.font(0)
                font.setBold(True)
                header.setFont(0, font)
                self.tree.addTopLevelItem(header)
                header.setFirstColumnSpanned(True)
                current = section
            self.tree.addTopLevelItem(QTreeWidgetItem(["    " + keys, text]))

    def entry_count(self) -> int:
        """Number of shortcut rows shown (section headers excluded)."""
        return sum(1 for i in range(self.tree.topLevelItemCount())
                   if self.tree.topLevelItem(i).text(1))


class AboutDialog(QDialog):
    """Help > About: version information and the team."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("act.about"))
        layout = QVBoxLayout(self)
        try:
            import matplotlib

            mpl = matplotlib.__version__
        except ImportError:  # pragma: no cover - matplotlib is a requirement
            mpl = "-"
        team = "".join(f"<li>{name}</li>" for name in TEAM_MEMBERS)
        html = t("about.rich", name=APP_NAME, version=__version__, team=team,
                 sqlite=sqlite3.sqlite_version, python=platform.python_version(),
                 qt=qVersion(), pyside=pyside_version, mpl=mpl)
        self.label = QLabel(html)
        self.label.setTextFormat(Qt.TextFormat.RichText)
        self.label.setOpenExternalLinks(True)
        self.label.setWordWrap(True)
        self.label.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        self.label.setMinimumWidth(460)
        layout.addWidget(self.label)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


def _plain(label: str) -> str:
    """Menu/button text without mnemonic '&', leading symbols and trailing dots."""
    text = label.replace("&&", "\0").replace("&", "").replace("\0", "&")
    return text.lstrip("▶■★ ").rstrip(".… ")
