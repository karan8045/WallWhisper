"""Coordinate mapping from normalized surface space to canvas, screen, and rotated layouts."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ScreenTarget:
    left: int = 0
    top: int = 0
    width: int = 1920
    height: int = 1080
    scale_factor: float = 1.0


class CoordinateMapper:
    """Maps normalized [0, 1]² coordinates across mirrors, rotations, canvases, and monitors."""

    def __init__(
        self,
        rotation_deg: int = 0,
        flip_x: bool = False,
        flip_y: bool = False,
        screen: ScreenTarget | None = None,
    ) -> None:
        self.rotation_deg = rotation_deg % 360
        self.flip_x = flip_x
        self.flip_y = flip_y
        self.screen = screen or ScreenTarget()

    def apply_orientation(self, nx: float, ny: float) -> tuple[float, float]:
        x, y = nx, ny
        if self.flip_x:
            x = 1.0 - x
        if self.flip_y:
            y = 1.0 - y
        if self.rotation_deg == 90:
            x, y = 1.0 - y, x
        elif self.rotation_deg == 180:
            x, y = 1.0 - x, 1.0 - y
        elif self.rotation_deg == 270:
            x, y = y, 1.0 - x
        return (x, y)

    @staticmethod
    def clamp_norm(nx: float, ny: float) -> tuple[float, float]:
        return (max(0.0, min(1.0, nx)), max(0.0, min(1.0, ny)))

    @staticmethod
    def is_inside(nx: float, ny: float, margin: float = 0.0) -> bool:
        return (-margin <= nx <= 1.0 + margin) and (-margin <= ny <= 1.0 + margin)

    def to_canvas(self, nx: float, ny: float, width: float, height: float) -> tuple[float, float]:
        ox, oy = self.apply_orientation(nx, ny)
        ox, oy = self.clamp_norm(ox, oy)
        return (ox * width, oy * height)

    def to_screen(self, nx: float, ny: float) -> tuple[int, int]:
        ox, oy = self.apply_orientation(nx, ny)
        ox, oy = self.clamp_norm(ox, oy)
        sx = int(round(self.screen.left + ox * self.screen.width))
        sy = int(round(self.screen.top + oy * self.screen.height))
        return (sx, sy)

    def screen_delta(self, dx_norm: float, dy_norm: float, sensitivity: float = 1.6) -> tuple[float, float]:
        return (
            dx_norm * self.screen.width * sensitivity,
            dy_norm * self.screen.height * sensitivity,
        )
