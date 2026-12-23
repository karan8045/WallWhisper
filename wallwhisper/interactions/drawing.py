"""Drawing studio data model with layers, undo/redo, shape recognition, SVG/JSON export."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class BrushTool(str, Enum):
    PENCIL = "pencil"
    PEN = "pen"
    BRUSH = "brush"
    HIGHLIGHTER = "highlighter"
    ERASER = "eraser"
    LINE = "line"
    RECT = "rect"
    CIRCLE = "circle"


@dataclass
class Stroke:
    tool: BrushTool
    color: str
    width: float
    opacity: float
    points: list[tuple[float, float]] = field(default_factory=list)
    layer: int = 0
    shape_kind: str | None = None  # optional recognized "line" | "rect" | "circle"


def recognize_shape(points: list[tuple[float, float]]) -> str | None:
    """Lightweight geometric recognizer converting rough strokes into clean shapes."""
    if len(points) < 6:
        return None
    x0, y0 = points[0]
    x1, y1 = points[-1]
    direct = math.hypot(x1 - x0, y1 - y0)
    total = sum(math.hypot(points[i][0] - points[i - 1][0], points[i][1] - points[i - 1][1]) for i in range(1, len(points)))
    if total < 0.04:
        return None
    # Straight line check
    if direct / total > 0.90:
        return "line"
    # Closed loop checks
    if direct < total * 0.25:
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        cx = sum(xs) / len(xs)
        cy = sum(ys) / len(ys)
        radii = [math.hypot(x - cx, y - cy) for x, y in points]
        mean_r = sum(radii) / len(radii)
        if mean_r > 0.02:
            var = sum((r - mean_r) ** 2 for r in radii) / len(radii)
            cv = math.sqrt(var) / mean_r
            if cv < 0.20:
                return "circle"
        return "rect"
    return None


class DrawingDocument:
    """Multi-layer vector drawing model supporting undo/redo, JSON save/load, and SVG export."""

    def __init__(self, num_layers: int = 3) -> None:
        self.num_layers = num_layers
        self.active_layer = 0
        self.layer_visible = [True] * num_layers
        self.strokes: list[Stroke] = []
        self._redo_stack: list[Stroke] = []

    def add_stroke(self, stroke: Stroke) -> None:
        stroke.layer = self.active_layer
        self.strokes.append(stroke)
        self._redo_stack.clear()

    def undo(self) -> bool:
        if not self.strokes:
            return False
        self._redo_stack.append(self.strokes.pop())
        return True

    def redo(self) -> bool:
        if not self._redo_stack:
            return False
        self.strokes.append(self._redo_stack.pop())
        return True

    def clear(self, layer_only: bool = False) -> None:
        if layer_only:
            self.strokes = [s for s in self.strokes if s.layer != self.active_layer]
        else:
            self.strokes.clear()
        self._redo_stack.clear()

    def to_svg(self, width: int = 1280, height: int = 720) -> str:
        lines = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">',
            '  <rect width="100%" height="100%" fill="#090B10"/>',
        ]
        for s in self.strokes:
            if not self.layer_visible[s.layer] or s.tool == BrushTool.ERASER or len(s.points) < 2:
                continue
            pts = [(x * width, y * height) for x, y in s.points]
            if s.shape_kind == "circle" or s.tool == BrushTool.CIRCLE:
                xs = [p[0] for p in pts]
                ys = [p[1] for p in pts]
                cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
                rx, ry = max(1.0, (max(xs) - min(xs)) / 2), max(1.0, (max(ys) - min(ys)) / 2)
                lines.append(
                    f'  <ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{rx:.1f}" ry="{ry:.1f}" '
                    f'fill="none" stroke="{s.color}" stroke-width="{s.width:.1f}" stroke-opacity="{s.opacity:.2f}"/>'
                )
            elif s.shape_kind == "rect" or s.tool == BrushTool.RECT:
                xs = [p[0] for p in pts]
                ys = [p[1] for p in pts]
                lines.append(
                    f'  <rect x="{min(xs):.1f}" y="{min(ys):.1f}" width="{max(xs)-min(xs):.1f}" height="{max(ys)-min(ys):.1f}" '
                    f'fill="none" stroke="{s.color}" stroke-width="{s.width:.1f}" stroke-opacity="{s.opacity:.2f}"/>'
                )
            else:
                d = f"M {pts[0][0]:.1f} {pts[0][1]:.1f} " + " ".join(f"L {p[0]:.1f} {p[1]:.1f}" for p in pts[1:])
                lines.append(
                    f'  <path d="{d}" fill="none" stroke="{s.color}" stroke-width="{s.width:.1f}" '
                    f'stroke-linecap="round" stroke-linejoin="round" stroke-opacity="{s.opacity:.2f}"/>'
                )
        lines.append("</svg>")
        return "\n".join(lines)

    def export_svg(self, path: Path, width: int = 1280, height: int = 720) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.to_svg(width, height), encoding="utf-8")
        return path

    def to_json_dict(self) -> dict[str, object]:
        return {
            "num_layers": self.num_layers,
            "layer_visible": list(self.layer_visible),
            "strokes": [
                {
                    "tool": s.tool.value,
                    "color": s.color,
                    "width": s.width,
                    "opacity": s.opacity,
                    "layer": s.layer,
                    "shape_kind": s.shape_kind,
                    "points": [[x, y] for x, y in s.points],
                }
                for s in self.strokes
            ],
        }

    def export_json(self, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_json_dict(), indent=2), encoding="utf-8")
        return path

    def load_json(self, path: Path) -> None:
        data = json.loads(path.read_text(encoding="utf-8"))
        self.strokes.clear()
        self._redo_stack.clear()
        for item in data.get("strokes", []):
            self.strokes.append(
                Stroke(
                    tool=BrushTool(item["tool"]),
                    color=str(item["color"]),
                    width=float(item["width"]),
                    opacity=float(item["opacity"]),
                    layer=int(item.get("layer", 0)),
                    shape_kind=item.get("shape_kind"),
                    points=[(float(p[0]), float(p[1])) for p in item.get("points", [])],
                )
            )
