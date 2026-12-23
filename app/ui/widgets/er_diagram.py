"""ER diagram view: draggable table boxes and foreign-key arrows (QGraphicsScene)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetricsF,
    QImage,
    QPainter,
    QPainterPath,
    QPainterPathStroker,
    QPen,
    QPolygonF,
    QWheelEvent,
)
from PySide6.QtWidgets import (
    QApplication,
    QGraphicsItem,
    QGraphicsObject,
    QGraphicsPathItem,
    QGraphicsScene,
    QGraphicsView,
    QWidget,
)

from app.core.er_model import ErModel, ErRelation, ErTable, auto_layout

ROW_H = 20.0
HEADER_H = 26.0
PAD = 8.0
TABLE_COLOR = QColor("#3d6fb6")
VIEW_COLOR = QColor("#7b5aa6")
PK_COLOR = QColor("#c99a06")
FK_COLOR = QColor("#2a8a7a")


class TableItem(QGraphicsObject):
    """A movable box showing a table name and its columns."""

    activated = Signal(str)

    def __init__(self, table: ErTable, show_types: bool, font: QFont) -> None:
        super().__init__()
        self.table = table
        self.relations: list[RelationItem] = []
        self._font = QFont(font)
        self._bold = QFont(font)
        self._bold.setBold(True)
        self._small = QFont(font)
        self._small.setPointSizeF(max(6.0, font.pointSizeF() * 0.75))
        self._small.setBold(True)
        self._show_types = show_types
        fm, bold_fm, small_fm = (QFontMetricsF(f) for f in (self._font, self._bold, self._small))
        self._badge_w = small_fm.horizontalAdvance("PK FK") + 6
        names = [c.name for c in table.columns] or [""]
        self._name_w = max(bold_fm.horizontalAdvance(n) for n in names)
        self._type_w = max((fm.horizontalAdvance(c.type) for c in table.columns), default=0.0)
        body_w = PAD + self._badge_w + self._name_w + PAD
        if show_types and self._type_w:
            body_w += 16 + self._type_w
        title_w = bold_fm.horizontalAdvance(table.name) + 2 * PAD + 10
        self.width = max(140.0, body_w, title_w)
        self.height = HEADER_H + ROW_H * len(table.columns) + 6
        self.setFlags(QGraphicsItem.GraphicsItemFlag.ItemIsMovable
                      | QGraphicsItem.GraphicsItemFlag.ItemIsSelectable
                      | QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges)
        self.setCursor(Qt.CursorShape.SizeAllCursor)
        self.setZValue(1)
        cols = ", ".join(c.name for c in table.columns[:12])
        self.setToolTip(f"{table.name}\n{cols}{' …' if len(table.columns) > 12 else ''}")

    @property
    def name(self) -> str:
        """Table name."""
        return self.table.name

    def boundingRect(self) -> QRectF:  # noqa: N802
        return QRectF(-1, -1, self.width + 5, self.height + 5)

    def column_anchor_y(self, column: str) -> float:
        """Scene y coordinate of the middle of a column row (header if unknown)."""
        for i, col in enumerate(self.table.columns):
            if col.name.lower() == column.lower():
                return self.y() + HEADER_H + ROW_H * i + ROW_H / 2 + 3
        return self.y() + HEADER_H / 2

    def paint(self, painter: QPainter, _option, _widget=None) -> None:
        pal = QApplication.palette()
        rect = QRectF(0, 0, self.width, self.height)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 40))
        painter.drawRoundedRect(rect.translated(3, 3), 6, 6)
        border = QPen(pal.highlight().color(), 2.5) if self.isSelected() else QPen(pal.mid(), 1)
        painter.setPen(border)
        painter.setBrush(pal.base())
        painter.drawRoundedRect(rect, 6, 6)

        header = QPainterPath()
        header.addRoundedRect(QRectF(0, 0, self.width, HEADER_H), 6, 6)
        header.addRect(QRectF(0, HEADER_H - 6, self.width, 6))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.fillPath(header.simplified(), VIEW_COLOR if self.table.is_view else TABLE_COLOR)
        painter.setPen(QColor("white"))
        painter.setFont(self._bold)
        painter.drawText(QRectF(PAD, 0, self.width - 2 * PAD, HEADER_H),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                         self.table.name)

        text_color = pal.text().color()
        type_color = pal.placeholderText().color()
        for i, col in enumerate(self.table.columns):
            top = HEADER_H + 3 + ROW_H * i
            if i % 2:
                painter.fillRect(QRectF(1, top, self.width - 2, ROW_H), pal.alternateBase())
            x = PAD
            painter.setFont(self._small)
            for flag, label, color in ((col.pk, "PK", PK_COLOR), (col.fk, "FK", FK_COLOR)):
                if flag:
                    painter.setPen(color)
                    painter.drawText(QRectF(x, top, 24, ROW_H), Qt.AlignmentFlag.AlignVCenter,
                                     label)
                x += QFontMetricsF(self._small).horizontalAdvance("PK ") + 1
            painter.setPen(text_color)
            painter.setFont(self._bold if col.pk or col.not_null else self._font)
            name_x = PAD + self._badge_w
            painter.drawText(QRectF(name_x, top, self._name_w + 4, ROW_H),
                             Qt.AlignmentFlag.AlignVCenter, col.name)
            if self._show_types and col.type:
                painter.setPen(type_color)
                painter.setFont(self._font)
                painter.drawText(QRectF(name_x, top, self.width - name_x - PAD, ROW_H),
                                 Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
                                 col.type)

    def itemChange(self, change, value):  # noqa: N802
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            for relation in self.relations:
                relation.update_path()
        return super().itemChange(change, value)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        self.activated.emit(self.table.name)
        super().mouseDoubleClickEvent(event)


class RelationItem(QGraphicsPathItem):
    """A curved arrow from the referencing column to the referenced column."""

    def __init__(self, relation: ErRelation, child: TableItem, parent: TableItem) -> None:
        super().__init__()
        self.relation = relation
        self.child = child
        self.parent_table = parent
        self._end = QPointF()
        self._end_dir = 1.0
        self._start = QPointF()
        self.setZValue(0)
        cols = ", ".join(relation.columns)
        refs = ", ".join(relation.ref_columns)
        self.setToolTip(f"{relation.table}({cols}) → {relation.ref_table}({refs})\n"
                        f"ON DELETE {relation.on_delete} · ON UPDATE {relation.on_update}")
        child.relations.append(self)
        if parent is not child:
            parent.relations.append(self)
        self.update_path()

    def update_path(self) -> None:
        """Recompute the curve after a box moved."""
        c, p, rel = self.child, self.parent_table, self.relation
        cy = c.column_anchor_y(rel.columns[0])
        py = p.column_anchor_y(rel.ref_columns[0] if rel.ref_columns else "")
        c_left, c_right = c.x(), c.x() + c.width
        p_left, p_right = p.x(), p.x() + p.width
        path = QPainterPath()
        if not rel.is_self and c_right + 30 < p_left:
            start, end, self._end_dir = QPointF(c_right, cy), QPointF(p_left, py), 1.0
            dx = max(40.0, (end.x() - start.x()) / 2)
            controls = (QPointF(start.x() + dx, cy), QPointF(end.x() - dx, py))
        elif not rel.is_self and p_right + 30 < c_left:
            start, end, self._end_dir = QPointF(c_left, cy), QPointF(p_right, py), -1.0
            dx = max(40.0, (start.x() - end.x()) / 2)
            controls = (QPointF(start.x() - dx, cy), QPointF(end.x() + dx, py))
        else:  # self reference or stacked boxes: loop out on the right side
            start, end, self._end_dir = QPointF(c_right, cy), QPointF(p_right, py), -1.0
            bulge = max(c_right, p_right) + 45 + abs(cy - py) * 0.08
            controls = (QPointF(bulge, cy), QPointF(bulge, py))
        path.moveTo(start)
        path.cubicTo(controls[0], controls[1], end)
        self._start, self._end = start, end
        self.prepareGeometryChange()
        self.setPath(path)

    def _highlighted(self) -> bool:
        return self.child.isSelected() or self.parent_table.isSelected()

    def boundingRect(self) -> QRectF:  # noqa: N802
        return self.path().boundingRect().adjusted(-14, -14, 14, 14)

    def shape(self) -> QPainterPath:
        stroker = QPainterPathStroker()
        stroker.setWidth(8)
        return stroker.createStroke(self.path())

    def paint(self, painter: QPainter, _option, _widget=None) -> None:
        pal = QApplication.palette()
        if self._highlighted():
            color, width = pal.highlight().color(), 2.4
        else:
            color = QColor(pal.text().color())
            color.setAlpha(150)
            width = 1.4
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(color, width))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(self.path())
        tip = self._end
        back = tip.x() - self._end_dir * 11
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(color))
        painter.drawPolygon(QPolygonF([tip, QPointF(back, tip.y() - 5),
                                       QPointF(back, tip.y() + 5)]))
        painter.drawEllipse(self._start, 3.2, 3.2)


class ErDiagramView(QGraphicsView):
    """Shows an :class:`ErModel`; boxes can be dragged, Ctrl+wheel zooms."""

    table_activated = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setRenderHints(QPainter.RenderHint.Antialiasing
                            | QPainter.RenderHint.TextAntialiasing)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
        self.items_by_name: dict[str, TableItem] = {}
        self.relation_items: list[RelationItem] = []
        self.model = ErModel()
        self.show_types = True
        self._new_scene()

    def _new_scene(self) -> None:
        old = self.scene()
        scene = QGraphicsScene(self)
        scene.selectionChanged.connect(self._on_selection_changed)
        self.setScene(scene)
        if old is not None:
            old.deleteLater()

    # ------------------------------------------------------------------ content
    def set_model(self, model: ErModel,
                  positions: dict[str, tuple[float, float]] | None = None) -> None:
        """Rebuild the diagram; known positions are kept, new tables are auto-placed."""
        self.model = model
        self._new_scene()
        self.items_by_name = {}
        self.relation_items = []
        font = self.font()
        for table in model.tables:
            item = TableItem(table, self.show_types, font)
            item.activated.connect(self.table_activated)
            self.scene().addItem(item)
            self.items_by_name[table.name] = item
        self._place(positions or {})
        for relation in model.relations:
            child = self.items_by_name.get(relation.table)
            parent = self.items_by_name.get(relation.ref_table)
            if child is not None and parent is not None:
                item = RelationItem(relation, child, parent)
                self.scene().addItem(item)
                self.relation_items.append(item)

    def _place(self, stored: dict[str, tuple[float, float]]) -> None:
        sizes = {n: (i.width, i.height) for n, i in self.items_by_name.items()}
        auto = auto_layout(self.model, sizes)
        known = {n: stored[n] for n in self.items_by_name if n in stored}
        missing = [n for n in self.items_by_name if n not in known]
        offset_x = 0.0
        if known and missing:
            offset_x = max(x + sizes[n][0] for n, (x, _y) in known.items()) + 90
            offset_x -= min(auto[n][0] for n in missing)
        for name, item in self.items_by_name.items():
            if name in known:
                item.setPos(*known[name])
            else:
                x, y = auto.get(name, (0.0, 0.0))
                item.setPos(x + offset_x, y)

    def auto_arrange(self) -> None:
        """Forget manual positions and lay the boxes out automatically."""
        self._place({})
        self.fit()

    def positions(self) -> dict[str, tuple[float, float]]:
        """Current top-left position of every box."""
        return {n: (i.x(), i.y()) for n, i in self.items_by_name.items()}

    def _on_selection_changed(self) -> None:
        for item in self.relation_items:
            item.update()

    # ------------------------------------------------------------------ zoom
    def zoom(self, factor: float) -> None:
        """Scale the view, keeping the zoom between 10% and 400%."""
        current = self.transform().m11()
        factor = max(0.1 / current, min(4.0 / current, factor))
        self.scale(factor, factor)

    def reset_zoom(self) -> None:
        """Back to 100%."""
        self.resetTransform()

    def fit(self) -> None:
        """Zoom so that the whole diagram is visible (never above 100%)."""
        rect = self.scene().itemsBoundingRect()
        if rect.isEmpty():
            return
        self.fitInView(rect.adjusted(-30, -30, 30, 30), Qt.AspectRatioMode.KeepAspectRatio)
        if self.transform().m11() > 1.0:
            self.resetTransform()
            self.centerOn(rect.center())

    def zoom_percent(self) -> int:
        """Current zoom level in percent."""
        return round(self.transform().m11() * 100)

    def wheelEvent(self, event: QWheelEvent) -> None:  # noqa: N802
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.zoom(1.15 if event.angleDelta().y() > 0 else 1 / 1.15)
            event.accept()
        else:
            super().wheelEvent(event)

    def drawBackground(self, painter: QPainter, rect: QRectF) -> None:  # noqa: N802
        pal = QApplication.palette()
        painter.fillRect(rect, pal.window())
        grid = QColor(pal.mid().color())
        grid.setAlpha(45)
        painter.setPen(QPen(grid, 0))
        step = 25
        left = int(rect.left()) - int(rect.left()) % step
        top = int(rect.top()) - int(rect.top()) % step
        x = left
        while x < rect.right():
            painter.drawLine(QPointF(x, rect.top()), QPointF(x, rect.bottom()))
            x += step
        y = top
        while y < rect.bottom():
            painter.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
            y += step

    # ------------------------------------------------------------------ export
    def render_image(self, scale: float = 2.0) -> QImage:
        """Render the whole diagram to an image (selection hidden)."""
        selected = self.scene().selectedItems()
        self.scene().clearSelection()
        source = self.scene().itemsBoundingRect().adjusted(-20, -20, 20, 20)
        size = QSize(max(1, int(source.width() * scale)), max(1, int(source.height() * scale)))
        image = QImage(size, QImage.Format.Format_ARGB32)
        image.fill(QApplication.palette().window().color())
        painter = QPainter(image)
        painter.setRenderHints(QPainter.RenderHint.Antialiasing
                               | QPainter.RenderHint.TextAntialiasing)
        self.scene().render(painter, QRectF(image.rect()), source)
        painter.end()
        for item in selected:
            item.setSelected(True)
        return image

    def export(self, path: str | Path) -> bool:
        """Save the diagram as PNG (or SVG when the file name ends with .svg)."""
        target = Path(path)
        if target.suffix.lower() == ".svg":
            from PySide6.QtSvg import QSvgGenerator

            source = self.scene().itemsBoundingRect().adjusted(-20, -20, 20, 20)
            generator = QSvgGenerator()
            generator.setFileName(str(target))
            generator.setSize(source.size().toSize())
            generator.setViewBox(QRectF(0, 0, source.width(), source.height()))
            generator.setTitle(target.stem)
            painter = QPainter(generator)
            self.scene().render(painter, QRectF(0, 0, source.width(), source.height()), source)
            painter.end()
            return target.exists()
        return self.render_image().save(str(target))
