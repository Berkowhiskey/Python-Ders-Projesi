"""Plot dock: line / scatter / bar charts of Browse Data or SQL results (matplotlib)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDockWidget,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.core.plot_data import (
    X_CATEGORY,
    X_DATE,
    PlotData,
    numeric_columns,
    prepare_plot,
)
from app.ui.i18n import t

SOURCE_BROWSE, SOURCE_SQL = "browse", "sql"
CHART_LINE, CHART_SCATTER, CHART_BAR = "line", "scatter", "bar"
MAX_BAR_LABELS = 30
# (title, columns, rows); ``load_all`` asks the browse source to fetch every row
DataProvider = Callable[[str, bool], tuple[str, list[str], list]]


class PlotDock(QDockWidget):
    """Choose X and Y columns of the current grid and draw a chart."""

    def __init__(self, provider: DataProvider, parent: QWidget | None = None) -> None:
        super().__init__(t("dock.plot"), parent)
        self.setObjectName("PlotDock")
        self._provider = provider
        self._columns: list[str] = []
        self._rows: list = []
        self._title = ""
        self.canvas = None
        self.figure = None
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(4, 4, 4, 4)
        form = QFormLayout()
        self.source_combo = QComboBox()
        self.source_combo.addItem(t("plot.source_browse"), SOURCE_BROWSE)
        self.source_combo.addItem(t("plot.source_sql"), SOURCE_SQL)
        self.x_combo = QComboBox()
        self.chart_combo = QComboBox()
        for key in (CHART_LINE, CHART_SCATTER, CHART_BAR):
            self.chart_combo.addItem(t(f"plot.{key}"), key)
        form.addRow(t("plot.source"), self.source_combo)
        form.addRow(t("plot.x"), self.x_combo)
        form.addRow(t("plot.type"), self.chart_combo)
        layout.addLayout(form)
        layout.addWidget(QLabel(t("plot.y")))
        self.y_list = QListWidget()
        self.y_list.setMaximumHeight(110)
        layout.addWidget(self.y_list)
        options = QHBoxLayout()
        self.all_rows_check = QCheckBox(t("plot.all_rows"))
        self.refresh_button = QPushButton(t("plot.refresh"))
        self.save_button = QPushButton(t("plot.save"))
        options.addWidget(self.all_rows_check)
        options.addStretch()
        options.addWidget(self.refresh_button)
        options.addWidget(self.save_button)
        layout.addLayout(options)
        self.info = QLabel()
        self.info.setObjectName("hintLabel")
        layout.addWidget(self.info)
        self._plot_area = QVBoxLayout()
        layout.addLayout(self._plot_area, 1)
        self.setWidget(body)

        self.source_combo.currentIndexChanged.connect(lambda _i: self.reload_data())
        self.all_rows_check.toggled.connect(lambda _c: self.reload_data())
        self.refresh_button.clicked.connect(self.reload_data)
        self.x_combo.currentIndexChanged.connect(lambda _i: self.draw())
        self.chart_combo.currentIndexChanged.connect(lambda _i: self.draw())
        self.y_list.itemChanged.connect(lambda _item: self.draw())
        self.save_button.clicked.connect(self._on_save_clicked)
        self.visibilityChanged.connect(self._on_visibility_changed)

    # ------------------------------------------------------------------ matplotlib
    def ensure_canvas(self) -> None:
        """Create the matplotlib canvas on first use (keeps start-up fast)."""
        if self.canvas is not None:
            return
        from matplotlib.backends.backend_qtagg import (
            FigureCanvasQTAgg,
            NavigationToolbar2QT,
        )
        from matplotlib.figure import Figure

        self.figure = Figure(figsize=(4, 3), layout="constrained")
        self.canvas = FigureCanvasQTAgg(self.figure)
        self.canvas.setMinimumHeight(180)
        self._plot_area.addWidget(NavigationToolbar2QT(self.canvas, self))
        self._plot_area.addWidget(self.canvas, 1)

    def _on_visibility_changed(self, visible: bool) -> None:
        if visible:
            self.reload_data()

    # ------------------------------------------------------------------ data
    def set_source(self, source: str) -> None:
        """Select Browse Data or SQL result as the data source."""
        index = self.source_combo.findData(source)
        if index >= 0 and index != self.source_combo.currentIndex():
            self.source_combo.setCurrentIndex(index)
        else:
            self.reload_data()

    def source_changed(self, source: str) -> None:
        """Called when a grid got new data; reloads only if it is the shown source."""
        if self.source_combo.currentData() == source and self.isVisible():
            self.reload_data()

    def reload_data(self) -> None:
        """Fetch columns/rows from the provider, keep the column choices if possible."""
        source = self.source_combo.currentData()
        title, columns, rows = self._provider(source, self.all_rows_check.isChecked())
        same_columns = columns == self._columns
        old_x = self.x_combo.currentText()
        old_y = self.selected_y_names()
        self._columns, self._rows, self._title = columns, list(rows), title
        widgets = (self.x_combo, self.y_list)
        for widget in widgets:
            widget.blockSignals(True)
        self.x_combo.clear()
        self.x_combo.addItem(t("plot.row_number"), None)
        for i, name in enumerate(columns):
            self.x_combo.addItem(name, i)
        self.y_list.clear()
        numeric = set(numeric_columns(self._rows, len(columns)))
        for i, name in enumerate(columns):
            item = QListWidgetItem(name)
            item.setData(Qt.ItemDataRole.UserRole, i)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            checked = name in old_y if same_columns else False
            item.setCheckState(Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
            if i not in numeric:
                item.setForeground(QApplication.palette().placeholderText())
            self.y_list.addItem(item)
        if same_columns and old_x:
            self.x_combo.setCurrentText(old_x)
        elif not same_columns and numeric:
            # prefer a "value" column over keys such as id / musteri_id
            values = [i for i in sorted(numeric)
                      if columns[i].lower() != "id" and not columns[i].lower().endswith("_id")]
            first = values[0] if values else min(numeric)
            self.y_list.item(first).setCheckState(Qt.CheckState.Checked)
        for widget in widgets:
            widget.blockSignals(False)
        self.draw()

    def selected_y_names(self) -> list[str]:
        """Names of the checked Y columns."""
        return [self.y_list.item(i).text() for i in range(self.y_list.count())
                if self.y_list.item(i).checkState() == Qt.CheckState.Checked]

    def _selected_y(self) -> list[int]:
        return [self.y_list.item(i).data(Qt.ItemDataRole.UserRole)
                for i in range(self.y_list.count())
                if self.y_list.item(i).checkState() == Qt.CheckState.Checked]

    def current_data(self) -> PlotData:
        """The data that is (or would be) drawn."""
        return prepare_plot(self._columns, self._rows, self.x_combo.currentData(),
                            self._selected_y())

    # ------------------------------------------------------------------ drawing
    def draw(self) -> None:
        """Redraw the chart with the current choices."""
        self.ensure_canvas()
        pal = QApplication.palette()
        fg, bg = pal.text().color().name(), pal.base().color().name()
        self.figure.clear()
        self.figure.set_facecolor(pal.window().color().name())
        ax = self.figure.add_subplot(111)
        ax.set_facecolor(bg)
        for spine in ax.spines.values():
            spine.set_color(pal.mid().color().name())
        ax.tick_params(colors=fg, labelsize=8)
        data = self.current_data()
        if not self._columns:
            self.info.setText(t("plot.no_data"))
        elif data.is_empty:
            self.info.setText(t("plot.choose_y"))
        else:
            self._draw_series(ax, data)
            self.info.setText(t("plot.info", n=len(data.x), title=self._title))
            ax.set_xlabel(data.x_name, color=fg)
            if len(data.series) > 1:
                legend = ax.legend(fontsize=8, facecolor=bg, edgecolor=pal.mid().color().name())
                for text in legend.get_texts():
                    text.set_color(fg)
            elif data.series:
                ax.set_ylabel(data.series[0].name, color=fg)
            ax.grid(True, alpha=0.25)
        self.canvas.draw_idle()

    def _draw_series(self, ax, data: PlotData) -> None:
        chart = self.chart_combo.currentData()
        if chart == CHART_BAR:
            count = max(1, len(data.series))
            width = 0.8 / count
            positions = list(range(len(data.x)))
            for n, series in enumerate(data.series):
                offset = (n - (count - 1) / 2) * width
                heights = [v if v is not None else 0.0 for v in series.values]
                ax.bar([p + offset for p in positions], heights, width, label=series.name)
            labels = data.labels if data.x_kind == X_CATEGORY else [_label(x) for x in data.x]
            step = max(1, len(labels) // MAX_BAR_LABELS)
            ax.set_xticks(positions[::step], labels[::step], rotation=45, ha="right")
            return
        for series in data.series:
            pairs = [(x, y) for x, y in zip(data.x, series.values, strict=True) if y is not None]
            xs, ys = [p[0] for p in pairs], [p[1] for p in pairs]
            if chart == CHART_SCATTER:
                ax.scatter(xs, ys, s=14, label=series.name)
            else:
                ax.plot(xs, ys, marker="o" if len(xs) <= 60 else None, markersize=3,
                        linewidth=1.4, label=series.name)
        if data.x_kind == X_CATEGORY:
            step = max(1, len(data.labels) // MAX_BAR_LABELS)
            ax.set_xticks(data.x[::step], data.labels[::step], rotation=45, ha="right")
        elif data.x_kind == X_DATE:
            self.figure.autofmt_xdate()

    # ------------------------------------------------------------------ export
    def save_png(self, path: str | Path) -> None:
        """Save the current chart as an image (PNG by default)."""
        self.ensure_canvas()
        self.figure.savefig(str(path), dpi=150, facecolor=self.figure.get_facecolor())

    def _on_save_clicked(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, t("plot.save"), "plot.png", t("filter.png"))
        if not path:
            return
        try:
            self.save_png(path)
        except (OSError, ValueError) as exc:
            QMessageBox.critical(self, t("app.error"), str(exc))


def _label(value) -> str:
    if hasattr(value, "strftime"):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)
