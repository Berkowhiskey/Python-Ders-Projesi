"""CSV import wizard: options, live preview, new or existing table."""

from __future__ import annotations

import csv
import re
from pathlib import Path

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QRadioButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.core.import_export import CSV_ENCODINGS, CsvOptions, read_csv_preview
from app.ui import preferences
from app.ui.i18n import t

DELIMITERS = [(",", ","), (";", ";"), ("Tab", "\t"), ("|", "|")]
QUOTES = [('"', '"'), ("'", "'"), ("—", "")]


def delimiter_combo() -> QComboBox:
    """Editable combo with the common CSV separators."""
    combo = QComboBox()
    combo.setEditable(True)
    for label, value in DELIMITERS:
        combo.addItem(label, value)
    return combo


def combo_delimiter(combo: QComboBox) -> str:
    """Selected separator (typed text is used as-is)."""
    index = combo.findText(combo.currentText())
    if index >= 0 and combo.itemData(index) is not None:
        return combo.itemData(index)
    return combo.currentText()[:1] or ","


def quote_combo() -> QComboBox:
    """Combo with the quote characters (— = none)."""
    combo = QComboBox()
    for label, value in QUOTES:
        combo.addItem(label, value)
    return combo


def encoding_combo(default: str | None = None) -> QComboBox:
    """Combo with the supported encodings (default: the preferred CSV encoding)."""
    combo = QComboBox()
    combo.setEditable(True)
    combo.addItems(CSV_ENCODINGS)
    combo.setCurrentText(default or preferences.current().csv_encoding)
    return combo


def table_name_from_path(path: str | Path, existing: list[str] | None = None) -> str:
    """Suggest a table name from a file name that does not clash with ``existing``."""
    base = re.sub(r"\s+", "_", Path(path).stem.strip() or "imported")
    taken = {name.lower() for name in existing or []}
    name, n = base, 2
    while name.lower() in taken:
        name = f"{base}_{n}"
        n += 1
    return name


class ImportCsvDialog(QDialog):
    """Collect CSV import options; the caller performs the import."""

    def __init__(self, path: str, tables: list[str], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.path = path
        self._tables = {name.lower() for name in tables}
        self.setWindowTitle(t("dlg.import_csv", name=Path(path).name))
        self.resize(820, 600)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.header_check = QCheckBox(t("csv.header"))
        self.header_check.setChecked(True)
        self.delimiter = delimiter_combo()
        self.quote = quote_combo()
        self.encoding = encoding_combo()
        self.empty_null = QCheckBox(t("csv.empty_as_null"))
        self._guess_delimiter()
        form.addRow("", self.header_check)
        form.addRow(t("csv.delimiter"), self.delimiter)
        form.addRow(t("csv.quote"), self.quote)
        form.addRow(t("csv.encoding"), self.encoding)
        form.addRow("", self.empty_null)
        layout.addLayout(form)

        target = QHBoxLayout()
        self.new_radio = QRadioButton(t("csv.new_table"))
        self.new_radio.setChecked(True)
        self.name_edit = QLineEdit(table_name_from_path(path, tables))
        self.existing_radio = QRadioButton(t("csv.existing_table"))
        self.existing_combo = QComboBox()
        self.existing_combo.addItems(tables)
        self.existing_radio.setEnabled(bool(tables))
        target.addWidget(self.new_radio)
        target.addWidget(self.name_edit, 1)
        target.addWidget(self.existing_radio)
        target.addWidget(self.existing_combo, 1)
        layout.addLayout(target)

        layout.addWidget(QLabel(t("csv.preview")))
        self.preview = QTableWidget()
        layout.addWidget(self.preview, 1)
        self.status = QLabel()
        self.status.setObjectName("errorLabel")
        layout.addWidget(self.status)
        self.button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)
        layout.addWidget(self.button_box)

        for signal in (self.header_check.toggled, self.delimiter.currentTextChanged,
                       self.quote.currentIndexChanged, self.encoding.currentTextChanged,
                       self.new_radio.toggled, self.name_edit.textChanged):
            signal.connect(self._update_preview)
        self._update_preview()

    def _guess_delimiter(self) -> None:
        try:
            with open(self.path, newline="", encoding="utf-8", errors="replace") as handle:
                sample = handle.read(4096)
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        except (OSError, csv.Error):
            return
        for i, (_label, value) in enumerate(DELIMITERS):
            if value == dialect.delimiter:
                self.delimiter.setCurrentIndex(i)

    def options(self) -> CsvOptions:
        """Options chosen by the user."""
        return CsvOptions(
            delimiter=combo_delimiter(self.delimiter),
            quotechar=self.quote.currentData() or "",
            encoding=self.encoding.currentText(),
            has_header=self.header_check.isChecked(),
            empty_as_null=self.empty_null.isChecked(),
        )

    def create_new(self) -> bool:
        """True to create a new table, False to append to an existing one."""
        return self.new_radio.isChecked()

    def table_name(self) -> str:
        """Target table name."""
        return self.name_edit.text().strip() if self.create_new() \
            else self.existing_combo.currentText()

    def _update_preview(self, *_args) -> None:
        ok_button = self.button_box.button(QDialogButtonBox.StandardButton.Ok)
        try:
            columns, rows = read_csv_preview(self.path, self.options(), limit=50)
        except (OSError, UnicodeDecodeError, LookupError, csv.Error) as exc:
            self.preview.clear()
            self.preview.setRowCount(0)
            self.status.setText(t("csv.preview_error", error=exc))
            ok_button.setEnabled(False)
            return
        self.preview.clear()
        self.preview.setColumnCount(len(columns))
        self.preview.setHorizontalHeaderLabels(columns)
        self.preview.setRowCount(len(rows))
        for r, row in enumerate(rows):
            for c, value in enumerate(row[: len(columns)]):
                self.preview.setItem(r, c, QTableWidgetItem(value))
        clash = self.create_new() and self.table_name().lower() in self._tables
        if not columns:
            self.status.setText(t("csv.empty_file"))
        elif clash:
            self.status.setText(t("csv.table_exists", name=self.table_name()))
        else:
            self.status.setText("")
        ok_button.setEnabled(bool(columns) and bool(self.table_name()) and not clash)
