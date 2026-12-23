"""Edit > Preferences dialog (F29)."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from app.ui.dialogs.import_csv import encoding_combo
from app.ui.i18n import t
from app.ui.preferences import LIMITS, Preferences


class PreferencesDialog(QDialog):
    """Font sizes, default CSV encoding, lazy-load chunk size and NULL text."""

    def __init__(self, prefs: Preferences, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("prefs.title"))
        self.setMinimumWidth(480)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.editor_font = self._spin("editor_font_size", prefs.editor_font_size, " pt")
        self.ui_font = self._spin("ui_font_size", prefs.ui_font_size, " pt")
        self.ui_font.setSpecialValueText(t("prefs.system_default"))
        self.encoding = encoding_combo(prefs.csv_encoding)
        self.chunk = self._spin("chunk_size", prefs.chunk_size, "")
        self.chunk.setSingleStep(500)
        self.null_text = QLineEdit(prefs.null_text)
        self.null_text.setMaxLength(20)
        form.addRow(t("prefs.editor_font"), self.editor_font)
        form.addRow(t("prefs.ui_font"), self.ui_font)
        form.addRow(t("prefs.csv_encoding"), self.encoding)
        form.addRow(t("prefs.chunk"), self.chunk)
        form.addRow(t("prefs.null_text"), self.null_text)
        layout.addLayout(form)
        note = QLabel(t("prefs.note"))
        note.setObjectName("hintLabel")
        note.setWordWrap(True)
        layout.addWidget(note)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                                   | QDialogButtonBox.StandardButton.Cancel
                                   | QDialogButtonBox.StandardButton.RestoreDefaults)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        buttons.button(QDialogButtonBox.StandardButton.RestoreDefaults).clicked.connect(
            lambda: self.set_values(Preferences()))
        layout.addWidget(buttons)

    @staticmethod
    def _spin(name: str, value: int, suffix: str) -> QSpinBox:
        spin = QSpinBox()
        spin.setRange(*LIMITS[name])
        spin.setValue(value)
        spin.setSuffix(suffix)
        spin.setMinimumWidth(170)
        return spin

    def set_values(self, prefs: Preferences) -> None:
        """Show ``prefs`` in the widgets."""
        self.editor_font.setValue(prefs.editor_font_size)
        self.ui_font.setValue(prefs.ui_font_size)
        self.encoding.setCurrentText(prefs.csv_encoding)
        self.chunk.setValue(prefs.chunk_size)
        self.null_text.setText(prefs.null_text)

    def preferences(self) -> Preferences:
        """The edited values."""
        return Preferences(self.editor_font.value(), self.ui_font.value(),
                           self.encoding.currentText(), self.chunk.value(),
                           self.null_text.text()).normalized()
