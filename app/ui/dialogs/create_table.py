"""Create Table / Modify Table dialog with a field grid and live SQL preview."""

from __future__ import annotations

import copy
import re

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSplitter,
    QStyledItemDelegate,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.core.table_ops import (
    COMMON_TYPES,
    ColumnDef,
    TableDef,
    build_create_table_sql,
    validate_table_def,
)
from app.ui.i18n import t
from app.ui.widgets.sql_editor import SqlEditor

COL_NAME, COL_TYPE, COL_NN, COL_PK, COL_AI, COL_U, COL_DEFAULT, COL_CHECK, COL_FK = range(9)
BOOL_COLUMNS = {COL_NN: "not_null", COL_PK: "primary_key", COL_AI: "autoincrement",
                COL_U: "unique"}
_FK = re.compile(r"\s*([^()]+?)\s*(?:\(\s*([^()]+?)\s*\))?\s*")


class _TypeDelegate(QStyledItemDelegate):
    """Editable combo box with the common SQLite types."""

    def createEditor(self, parent, option, index):  # noqa: N802
        combo = QComboBox(parent)
        combo.setEditable(True)
        combo.addItems(COMMON_TYPES)
        return combo

    def setEditorData(self, editor, index):  # noqa: N802
        editor.setCurrentText(index.data() or "")

    def setModelData(self, editor, model, index):  # noqa: N802
        model.setData(index, editor.currentText())


def format_fk(col: ColumnDef) -> str:
    """'table(column)' text for the grid."""
    if not col.fk_table:
        return ""
    return f"{col.fk_table}({col.fk_column})" if col.fk_column else col.fk_table


def parse_fk(text: str) -> tuple[str | None, str | None]:
    """Parse 'table(column)' or 'table' typed in the grid."""
    match = _FK.fullmatch(text or "")
    if not text.strip() or not match:
        return None, None
    return match.group(1), match.group(2)


class CreateTableDialog(QDialog):
    """Used for both creating a table and modifying an existing one."""

    def __init__(self, table: TableDef | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.modify_mode = table is not None
        self.original = copy.deepcopy(table) if table else None
        self._def = copy.deepcopy(table) if table else TableDef(
            name="", columns=[ColumnDef("id", "INTEGER", not_null=True, primary_key=True,
                                        autoincrement=True)]
        )
        self._updating = False
        self.setWindowTitle(t("dlg.modify_table", name=table.name) if table
                            else t("dlg.create_table"))
        self.resize(950, 620)

        layout = QVBoxLayout(self)
        top = QHBoxLayout()
        top.addWidget(QLabel(t("dlg.table_name")))
        self.name_edit = QLineEdit(self._def.name)
        self.name_edit.textChanged.connect(self._on_changed)
        top.addWidget(self.name_edit, 1)
        self.without_rowid = QCheckBox("WITHOUT ROWID")
        self.without_rowid.setChecked(self._def.without_rowid)
        self.without_rowid.toggled.connect(self._on_changed)
        top.addWidget(self.without_rowid)
        layout.addLayout(top)

        buttons = QHBoxLayout()
        self.add_button = QPushButton(t("dlg.add_field"))
        self.remove_button = QPushButton(t("dlg.remove_field"))
        self.up_button = QPushButton(t("dlg.move_up"))
        self.down_button = QPushButton(t("dlg.move_down"))
        self.add_button.clicked.connect(self._on_add_clicked)
        self.remove_button.clicked.connect(self._on_remove_clicked)
        self.up_button.clicked.connect(lambda: self._move(-1))
        self.down_button.clicked.connect(lambda: self._move(1))
        for button in (self.add_button, self.remove_button, self.up_button, self.down_button):
            buttons.addWidget(button)
        buttons.addStretch()
        layout.addLayout(buttons)

        splitter = QSplitter(Qt.Orientation.Vertical)
        self.grid = QTableWidget(0, 9)
        self.grid.setHorizontalHeaderLabels([
            t("col.name"), t("col.type"), "NN", "PK", "AI", "U", t("dlg.default"),
            t("dlg.check"), t("dlg.foreign_key"),
        ])
        for col, tip in ((COL_NN, "dlg.tip_nn"), (COL_PK, "dlg.tip_pk"), (COL_AI, "dlg.tip_ai"),
                         (COL_U, "dlg.tip_u")):
            self.grid.horizontalHeaderItem(col).setToolTip(t(tip))
        self.grid.horizontalHeaderItem(COL_FK).setToolTip(t("dlg.tip_fk"))
        self.grid.setItemDelegateForColumn(COL_TYPE, _TypeDelegate(self.grid))
        self.grid.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.grid.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        widths = [160, 120, 40, 40, 40, 40, 130, 150, 160]
        for col, width in enumerate(widths):
            self.grid.setColumnWidth(col, width)
        self.grid.itemChanged.connect(self._on_item_changed)
        self.grid.itemSelectionChanged.connect(self._update_buttons)
        splitter.addWidget(self.grid)
        self.preview = SqlEditor()
        self.preview.setReadOnly(True)
        splitter.addWidget(self.preview)
        splitter.setSizes([330, 200])
        layout.addWidget(splitter, 1)

        self.error_label = QLabel()
        self.error_label.setStyleSheet("color: #c00000;")
        self.error_label.setWordWrap(True)
        layout.addWidget(self.error_label)
        if self.modify_mode:
            hint = QLabel(t("dlg.modify_hint"))
            hint.setWordWrap(True)
            hint.setStyleSheet("color: gray;")
            layout.addWidget(hint)
        self.button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)
        layout.addWidget(self.button_box)
        self._populate()
        if not self.modify_mode:
            self.name_edit.setFocus()

    # ------------------------------------------------------------------ grid <-> model
    def _populate(self, select_row: int | None = None) -> None:
        self._updating = True
        self.grid.setRowCount(len(self._def.columns))
        for row, col in enumerate(self._def.columns):
            values = {COL_NAME: col.name, COL_TYPE: col.type, COL_DEFAULT: col.default or "",
                      COL_CHECK: col.check or "", COL_FK: format_fk(col)}
            for column, text in values.items():
                self.grid.setItem(row, column, QTableWidgetItem(text))
            for column, attr in BOOL_COLUMNS.items():
                item = QTableWidgetItem()
                item.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled
                              | Qt.ItemFlag.ItemIsSelectable)
                item.setCheckState(Qt.CheckState.Checked if getattr(col, attr)
                                   else Qt.CheckState.Unchecked)
                self.grid.setItem(row, column, item)
        self._updating = False
        if select_row is not None and 0 <= select_row < self.grid.rowCount():
            self.grid.selectRow(select_row)
        self._on_changed()

    def _on_item_changed(self, item: QTableWidgetItem) -> None:
        if self._updating:
            return
        col = self._def.columns[item.row()]
        column = item.column()
        if column in BOOL_COLUMNS:
            setattr(col, BOOL_COLUMNS[column], item.checkState() == Qt.CheckState.Checked)
            if column == COL_AI and col.autoincrement:
                col.primary_key = True
                col.type = col.type or "INTEGER"
                self._populate(item.row())
                return
        elif column == COL_NAME:
            col.name = item.text().strip()
        elif column == COL_TYPE:
            col.type = item.text().strip()
        elif column == COL_DEFAULT:
            col.default = item.text() if item.text().strip() else None
        elif column == COL_CHECK:
            col.check = item.text().strip() or None
        elif column == COL_FK:
            col.fk_table, col.fk_column = parse_fk(item.text())
            if not col.fk_table:
                col.fk_actions = None
        self._on_changed()

    def _on_add_clicked(self) -> None:
        existing = {c.name.lower() for c in self._def.columns}
        n = len(self._def.columns) + 1
        while f"alan{n}" in existing:
            n += 1
        self._def.columns.append(ColumnDef(f"alan{n}", "TEXT"))
        self._populate(len(self._def.columns) - 1)
        self.grid.editItem(self.grid.item(len(self._def.columns) - 1, COL_NAME))

    def _selected_row(self) -> int:
        rows = {i.row() for i in self.grid.selectedIndexes()}
        return min(rows) if rows else -1

    def _on_remove_clicked(self) -> None:
        row = self._selected_row()
        if row >= 0:
            del self._def.columns[row]
            self._populate(min(row, len(self._def.columns) - 1))

    def _move(self, delta: int) -> None:
        row = self._selected_row()
        target = row + delta
        if row < 0 or not 0 <= target < len(self._def.columns):
            return
        cols = self._def.columns
        cols[row], cols[target] = cols[target], cols[row]
        self._populate(target)

    def _update_buttons(self) -> None:
        row = self._selected_row()
        self.remove_button.setEnabled(row >= 0)
        self.up_button.setEnabled(row > 0)
        self.down_button.setEnabled(0 <= row < len(self._def.columns) - 1)

    # ------------------------------------------------------------------ validation
    def _on_changed(self) -> None:
        self._def.name = self.name_edit.text().strip()
        self._def.without_rowid = self.without_rowid.isChecked()
        errors = validate_table_def(self._def)
        preview_def = copy.deepcopy(self._def)
        preview_def.name = preview_def.name or "?"
        self.preview.setPlainText(build_create_table_sql(preview_def) + ";")
        self.error_label.setText("\n".join(t(f"err.{code}", detail=detail)
                                           for code, detail in errors))
        self.button_box.button(QDialogButtonBox.StandardButton.Ok).setEnabled(not errors)
        self._update_buttons()

    def table_def(self) -> TableDef:
        """The definition built in the dialog."""
        return copy.deepcopy(self._def)

    def sql(self) -> str:
        """CREATE TABLE statement of the current definition."""
        return build_create_table_sql(self._def)
