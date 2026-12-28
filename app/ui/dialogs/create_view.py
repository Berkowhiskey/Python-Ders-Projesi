"""Create View and Create Trigger dialogs with SQL completion and a live preview."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.core.view_ops import (
    TABLE_TIMINGS,
    TRIGGER_EVENTS,
    VIEW_TIMINGS,
    TriggerDef,
    build_create_trigger_sql,
    build_create_view_sql,
    validate_trigger,
    validate_view,
)
from app.ui.i18n import t
from app.ui.widgets.sql_editor import SqlEditor


class _SqlObjectDialog(QDialog):
    """Common frame: a form, an SQL editor, a preview, an error line and OK / Cancel."""

    def __init__(self, title: str, editor_label: str, columns: dict[str, list[str]],
                 views: set[str], parent: QWidget | None) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(640, 600)
        layout = QVBoxLayout(self)
        self.form = QFormLayout()
        self.name_edit = QLineEdit()
        self.form.addRow(t("dlg.object_name"), self.name_edit)
        layout.addLayout(self.form)
        layout.addWidget(QLabel(editor_label))
        self.editor = SqlEditor()
        self.editor.set_schema(columns, views)
        layout.addWidget(self.editor, 3)
        layout.addWidget(QLabel(t("dlg.preview")))
        self.preview = SqlEditor()
        self.preview.setReadOnly(True)
        layout.addWidget(self.preview, 2)
        self.error_label = QLabel()
        self.error_label.setObjectName("errorLabel")
        self.error_label.setWordWrap(True)
        layout.addWidget(self.error_label)
        self.button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)
        layout.addWidget(self.button_box)
        self.name_edit.textChanged.connect(self._update_preview)
        self.editor.textChanged.connect(self._update_preview)

    def _show(self, sql: str, error: str | None) -> None:
        self.preview.setPlainText(sql + ";")
        self.error_label.setText(t(f"err.{error}") if error else "")
        self.button_box.button(QDialogButtonBox.StandardButton.Ok).setEnabled(error is None)

    def _update_preview(self, *_args) -> None:
        raise NotImplementedError


class CreateViewDialog(_SqlObjectDialog):
    """Name plus SELECT statement."""

    def __init__(self, columns: dict[str, list[str]], views: set[str],
                 parent: QWidget | None = None) -> None:
        super().__init__(t("act.create_view"), t("dlg.view_select"), columns, views, parent)
        self.editor.setPlaceholderText("SELECT ad, fiyat FROM urunler WHERE fiyat > 1000")
        self._update_preview()

    def view_name(self) -> str:
        """Name typed by the user."""
        return self.name_edit.text().strip()

    def select_sql(self) -> str:
        """The SELECT statement."""
        return self.editor.toPlainText()

    def _update_preview(self, *_args) -> None:
        self._show(build_create_view_sql(self.view_name() or "?", self.select_sql()),
                   validate_view(self.view_name(), self.select_sql()))


class CreateTriggerDialog(_SqlObjectDialog):
    """Timing, event, table, optional columns and WHEN condition, and the body."""

    def __init__(self, columns: dict[str, list[str]], views: set[str], table: str = "",
                 parent: QWidget | None = None) -> None:
        super().__init__(t("act.create_trigger"), t("dlg.trigger_body"), columns, views, parent)
        self._columns = columns
        self._views = views
        self.table_combo = QComboBox()
        self.table_combo.addItems(list(columns))
        self.timing_combo = QComboBox()
        self.event_combo = QComboBox()
        self.event_combo.addItems(TRIGGER_EVENTS)
        self.column_list = QListWidget()
        self.column_list.setMaximumHeight(90)
        self.column_label = QLabel(t("dlg.trigger_columns"))
        self.when_edit = QLineEdit()
        self.when_edit.setPlaceholderText("NEW.stok < 10")
        self.form.addRow(t("dlg.table"), self.table_combo)
        self.form.addRow(t("dlg.trigger_timing"), self.timing_combo)
        self.form.addRow(t("dlg.trigger_event"), self.event_combo)
        self.form.addRow(self.column_label, self.column_list)
        self.form.addRow(t("dlg.trigger_when"), self.when_edit)
        self.editor.setPlaceholderText(
            "UPDATE urunler SET stok = stok - NEW.adet WHERE id = NEW.urun_id;")
        if table in columns:
            self.table_combo.setCurrentText(table)
        self._on_table_changed()
        self.table_combo.currentTextChanged.connect(self._on_table_changed)
        self.timing_combo.currentTextChanged.connect(self._update_preview)
        self.event_combo.currentTextChanged.connect(self._update_preview)
        self.column_list.itemChanged.connect(self._update_preview)
        self.when_edit.textChanged.connect(self._update_preview)

    def _on_table_changed(self, *_args) -> None:
        table = self.table_combo.currentText()
        self.timing_combo.blockSignals(True)
        self.timing_combo.clear()  # views take INSTEAD OF triggers only, tables the others
        self.timing_combo.addItems(VIEW_TIMINGS if table in self._views else TABLE_TIMINGS)
        self.timing_combo.blockSignals(False)
        self.column_list.blockSignals(True)
        self.column_list.clear()
        for name in self._columns.get(table, []):
            item = QListWidgetItem(name)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Unchecked)
            self.column_list.addItem(item)
        self.column_list.blockSignals(False)
        self._update_preview()

    def trigger_def(self) -> TriggerDef:
        """The trigger described by the dialog."""
        items = [self.column_list.item(i) for i in range(self.column_list.count())]
        event = self.event_combo.currentText()
        return TriggerDef(
            name=self.name_edit.text().strip(),
            table=self.table_combo.currentText(),
            timing=self.timing_combo.currentText(),
            event=event,
            update_columns=[i.text() for i in items
                            if event == "UPDATE" and i.checkState() == Qt.CheckState.Checked],
            when=self.when_edit.text(),
            body=self.editor.toPlainText(),
        )

    def _update_preview(self, *_args) -> None:
        trigger = self.trigger_def()
        for widget in (self.column_label, self.column_list):
            widget.setVisible(trigger.event == "UPDATE")
        error = validate_trigger(trigger)
        trigger.name = trigger.name or "?"
        self._show(build_create_trigger_sql(trigger), error)
