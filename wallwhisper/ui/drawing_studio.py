"""Drawing Studio with layers, brushes, shape recognition, live finger drawing, and PNG/SVG/JSON export."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QMouseEvent, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from wallwhisper.core.application import WallWhisperEngine
from wallwhisper.interactions.drawing import BrushTool, DrawingDocument, Stroke, recognize_shape
from wallwhisper.ui.components.widgets import Card, section_header
from wallwhisper.ui.themes.dark import PALETTE


class _DrawingCanvas(QWidget):
    def __init__(self, doc: DrawingDocument) -> None:
        super().__init__()
        self.doc = doc
        self.setMinimumSize(540, 340)
        self.tool = BrushTool.PEN
        self.color = PALETTE["primary"]
        self.width_px = 4.0
        self.opacity = 1.0
        self.shape_recognition = False
        self._active: Stroke | None = None
        self.cursor_norm: tuple[float, float] | None = None
        self.setMouseTracking(True)

    def _to_norm(self, pos: QPointF) -> tuple[float, float]:
        return (
            max(0.0, min(1.0, pos.x() / max(1, self.width()))),
            max(0.0, min(1.0, pos.y() / max(1, self.height()))),
        )

    def begin_stroke(self, nx: float, ny: float) -> None:
        w = self.width_px * (3.0 if self.tool == BrushTool.HIGHLIGHTER else (4.0 if self.tool == BrushTool.ERASER else 1.0))
        op = 0.35 if self.tool == BrushTool.HIGHLIGHTER else self.opacity
        col = PALETTE["bg"] if self.tool == BrushTool.ERASER else self.color
        self._active = Stroke(tool=self.tool, color=col, width=w, opacity=op, points=[(nx, ny)])
        self.update()

    def move_stroke(self, nx: float, ny: float) -> None:
        self.cursor_norm = (nx, ny)
        if self._active is not None:
            pts = self._active.points
            if not pts or ((nx - pts[-1][0]) ** 2 + (ny - pts[-1][1]) ** 2) > 1e-5:
                pts.append((nx, ny))
        self.update()

    def end_stroke(self) -> None:
        if self._active is not None and len(self._active.points) >= 2:
            if self.shape_recognition and self._active.tool in (BrushTool.PEN, BrushTool.PENCIL, BrushTool.BRUSH):
                kind = recognize_shape(self._active.points)
                if kind:
                    self._active.shape_kind = kind
            self.doc.add_stroke(self._active)
        self._active = None
        self.update()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.begin_stroke(*self._to_norm(event.position()))

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        self.move_stroke(*self._to_norm(event.position()))

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.end_stroke()

    def paintEvent(self, _e: object) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(PALETTE["bg"]))

        # Subtle canvas border grid
        p.setPen(QPen(QColor("#1A202D"), 1.0))
        for i in range(1, 8):
            x = int(self.width() * i / 8)
            p.drawLine(x, 0, x, self.height())
        for i in range(1, 6):
            y = int(self.height() * i / 6)
            p.drawLine(0, y, self.width(), y)

        to_render = [s for s in self.doc.strokes if self.doc.layer_visible[s.layer]]
        if self._active is not None:
            to_render.append(self._active)

        w, h = self.width(), self.height()
        for s in to_render:
            if len(s.points) < 2:
                continue
            c = QColor(s.color)
            c.setAlphaF(max(0.05, min(1.0, s.opacity)))
            pen = QPen(c, s.width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)

            if s.tool == BrushTool.LINE or s.shape_kind == "line":
                p.drawLine(QPointF(s.points[0][0] * w, s.points[0][1] * h), QPointF(s.points[-1][0] * w, s.points[-1][1] * h))
            elif s.tool == BrushTool.RECT or s.shape_kind == "rect":
                xs = [pt[0] * w for pt in s.points]
                ys = [pt[1] * h for pt in s.points]
                p.drawRect(int(min(xs)), int(min(ys)), int(max(xs) - min(xs)), int(max(ys) - min(ys)))
            elif s.tool == BrushTool.CIRCLE or s.shape_kind == "circle":
                xs = [pt[0] * w for pt in s.points]
                ys = [pt[1] * h for pt in s.points]
                p.drawEllipse(int(min(xs)), int(min(ys)), int(max(xs) - min(xs)), int(max(ys) - min(ys)))
            else:
                path = QPainterPath(QPointF(s.points[0][0] * w, s.points[0][1] * h))
                for i in range(1, len(s.points) - 1):
                    mx = (s.points[i][0] + s.points[i + 1][0]) * 0.5 * w
                    my = (s.points[i][1] + s.points[i + 1][1]) * 0.5 * h
                    path.quadTo(QPointF(s.points[i][0] * w, s.points[i][1] * h), QPointF(mx, my))
                path.lineTo(QPointF(s.points[-1][0] * w, s.points[-1][1] * h))
                p.drawPath(path)

        if self.cursor_norm is not None:
            cx, cy = self.cursor_norm[0] * w, self.cursor_norm[1] * h
            p.setPen(QPen(QColor(PALETTE["primary"]), 1.5))
            p.drawEllipse(QPointF(cx, cy), 8, 8)
        p.end()


class DrawingStudioView(QWidget):
    def __init__(self, engine: WallWhisperEngine, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.engine = engine
        self.canvas = _DrawingCanvas(engine.drawing)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(10)
        root.addWidget(section_header("Drawing Studio", "Draw with your fingertip (Pinch / Contact / Dwell) or mouse. Export to PNG, SVG, or editable JSON."))

        bar = QHBoxLayout()
        self._tool_combo = QComboBox()
        self._tool_combo.addItems([t.value for t in BrushTool])
        self._tool_combo.currentTextChanged.connect(lambda v: setattr(self.canvas, "tool", BrushTool(v)))

        btn_color = QPushButton("Color")
        btn_color.clicked.connect(self._pick_color)

        self._size = QSlider(Qt.Orientation.Horizontal)
        self._size.setRange(1, 24)
        self._size.setValue(4)
        self._size.setFixedWidth(100)
        self._size.valueChanged.connect(lambda v: setattr(self.canvas, "width_px", float(v)))

        cb_shape = QCheckBox("Shape Assist")
        cb_shape.toggled.connect(lambda c: setattr(self.canvas, "shape_recognition", c))

        btn_undo = QPushButton("Undo")
        btn_undo.clicked.connect(lambda: (self.engine.drawing.undo(), self.canvas.update()))
        btn_redo = QPushButton("Redo")
        btn_redo.clicked.connect(lambda: (self.engine.drawing.redo(), self.canvas.update()))
        btn_clear = QPushButton("Clear")
        btn_clear.clicked.connect(lambda: (self.engine.drawing.clear(), self.canvas.update()))
        btn_svg = QPushButton("Export SVG")
        btn_svg.clicked.connect(self._export_svg)
        btn_png = QPushButton("Export PNG")
        btn_png.clicked.connect(self._export_png)
        btn_json = QPushButton("Save Project")
        btn_json.clicked.connect(self._export_json)

        for w in (QLabel("Tool:"), self._tool_combo, btn_color, QLabel("Size:"), self._size, cb_shape, btn_undo, btn_redo, btn_clear, btn_svg, btn_png, btn_json):
            bar.addWidget(w)
        bar.addStretch()
        root.addLayout(bar)

        card = Card()
        cl = QVBoxLayout(card)
        cl.setContentsMargins(6, 6, 6, 6)
        cl.addWidget(self.canvas)
        root.addWidget(card, 1)

    def _pick_color(self) -> None:
        c = QColorDialog.getColor(QColor(self.canvas.color), self, "Pick Brush Color")
        if c.isValid():
            self.canvas.color = c.name()

    def _export_svg(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export SVG", "wallwhisper_drawing.svg", "SVG Files (*.svg)")
        if path:
            self.engine.drawing.export_svg(Path(path))

    def _export_png(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export PNG", "wallwhisper_drawing.png", "PNG Images (*.png)")
        if path:
            self.canvas.grab().save(path, "PNG")

    def _export_json(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Save Drawing Project", "wallwhisper_drawing.json", "JSON Files (*.json)")
        if path:
            self.engine.drawing.export_json(Path(path))
