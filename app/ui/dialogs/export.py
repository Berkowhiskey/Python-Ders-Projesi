"""Export dialogs: CSV (table or query result) and SQL dump."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from app.core.import_export import CsvOptions
from app.ui.dialogs.import_csv import (
    combo_delimiter,
    delimiter_combo,
    encoding_combo,
    quote_combo,
)
from app.ui.i18n import t


class ExportCsvDialog(QDialog):
    """CSV export options; ``tables`` empty means a query result is exported."""

    def __init__(self, tables: list[str], current: str = "", parent: QWidget | None = None,
                 default_encoding: str | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("dlg.export_csv"))
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.table_combo = QComboBox()
        if tables:
            self.table_combo.addItems(tables)
            if current in tables:
                self.table_combo.setCurrentText(current)
            form.addRow(t("dlg.table"), self.table_combo)
        else:
            form.addRow(t("dlg.source"), QLabel(t("dlg.query_result")))
        self.header_check = QCheckBox(t("csv.header_out"))
        self.header_check.setChecked(True)
        self.delimiter = delimiter_combo()
        self.quote = quote_combo()
        self.encoding = encoding_combo(default_encoding)
        self.newline = QComboBox()
        self.newline.addItem("Windows (CRLF)", "\r\n")
        self.newline.addItem("Unix (LF)", "\n")
        form.addRow("", self.header_check)
        form.addRow(t("csv.delimiter"), self.delimiter)
        form.addRow(t("csv.quote"), self.quote)
        form.addRow(t("csv.encoding"), self.encoding)
        form.addRow(t("csv.newline"), self.newline)
        layout.addLayout(form)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def table(self) -> str:
        """Selected table ('' for a query result)."""
        return self.table_combo.currentText()

    def options(self) -> CsvOptions:
        """Chosen CSV options."""
        return CsvOptions(
            delimiter=combo_delimiter(self.delimiter),
            quotechar=self.quote.currentData() or "",
            encoding=self.encoding.currentText(),
            has_header=self.header_check.isChecked(),
        )

    def newline_value(self) -> str:
        """Line terminator."""
        return self.newline.currentData()


class ExportSqlDialog(QDialog):
    """SQL dump options: tables, schema/data selection."""

    def __init__(self, tables: list[str], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("dlg.export_sql"))
        self.resize(420, 480)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(t("dlg.tables_to_export")))
        self.table_list = QListWidget()
        for name in tables:
            item = QListWidgetItem(name)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
            self.table_list.addItem(item)
        layout.addWidget(self.table_list, 1)
        row = QHBoxLayout()
        select_all = QPushButton(t("dlg.select_all"))
        select_none = QPushButton(t("dlg.select_none"))
        select_all.clicked.connect(lambda: self._set_all(True))
        select_none.clicked.connect(lambda: self._set_all(False))
        row.addWidget(select_all)
        row.addWidget(select_none)
        row.addStretch()
        layout.addLayout(row)
        self.both_radio = QRadioButton(t("dump.schema_and_data"))
        self.schema_radio = QRadioButton(t("dump.schema_only"))
        self.data_radio = QRadioButton(t("dump.data_only"))
        self.both_radio.setChecked(True)
        for radio in (self.both_radio, self.schema_radio, self.data_radio):
            layout.addWidget(radio)
        self.others_check = QCheckBox(t("dump.other_objects"))
        self.others_check.setChecked(True)
        layout.addWidget(self.others_check)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _set_all(self, checked: bool) -> None:
        state = Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
        for i in range(self.table_list.count()):
            self.table_list.item(i).setCheckState(state)

    def selected_tables(self) -> list[str] | None:
        """Checked tables, or None when all tables are checked."""
        items = [self.table_list.item(i) for i in range(self.table_list.count())]
        checked = [i.text() for i in items if i.checkState() == Qt.CheckState.Checked]
        return None if len(checked) == len(items) else checked

    def include_schema(self) -> bool:
        """Write CREATE statements."""
        return not self.data_radio.isChecked()

    def include_data(self) -> bool:
        """Write INSERT statements."""
        return not self.schema_radio.isChecked()

    def include_other_objects(self) -> bool:
        """Also write indexes, triggers and views."""
        return self.others_check.isChecked()
