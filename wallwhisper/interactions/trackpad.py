"""Virtual trackpad engine supporting Absolute & Relative modes, scroll, drag, and gestures."""

from __future__ import annotations

from dataclasses import dataclass

from wallwhisper.automation.mouse_controller import MouseController
from wallwhisper.calibration.coordinate_mapper import CoordinateMapper
from wallwhisper.core.event_bus import EventType, InteractionEvent


@dataclass
class TrackpadSettings:
    relative_mode: bool = True
    sensitivity: float = 1.65
    acceleration: float = 1.25
    precision_mode: bool = False
    scroll_sensitivity: float = 18.0


class VirtualTrackpadEngine:
    """Translates standardized contact events into safe test cursor updates & optional OS mouse actions."""

    def __init__(self, mouse: MouseController, mapper: CoordinateMapper) -> None:
        self.mouse = mouse
        self.mapper = mapper
        self.settings = TrackpadSettings()
        self.cursor_norm: tuple[float, float] = (0.5, 0.5)
        self.is_dragging = False
        self.last_action = "Ready"
        self.click_count = 0
        self.scroll_offset = (0.0, 0.0)
        self._last_pt: tuple[float, float] | None = None

    def handle_event(self, event: InteractionEvent) -> None:
        et = event.event_type
        if et == EventType.POINTER_ENTER:
            self._last_pt = (event.norm_x, event.norm_y)
            return
        if et == EventType.POINTER_LEAVE:
            self._last_pt = None
            return

        if et in (EventType.POINTER_MOVE, EventType.TOUCH_MOVE, EventType.DRAG_MOVE):
            if self.settings.relative_mode:
                if self._last_pt is None:
                    self._last_pt = (event.norm_x, event.norm_y)
                    return
                dx = event.norm_x - self._last_pt[0]
                dy = event.norm_y - self._last_pt[1]
                self._last_pt = (event.norm_x, event.norm_y)
                mag = (dx * dx + dy * dy) ** 0.5
                gain = self.settings.sensitivity * (0.45 if self.settings.precision_mode else 1.0)
                if mag > 0.015:
                    gain *= self.settings.acceleration
                nx = max(0.0, min(1.0, self.cursor_norm[0] + dx * gain))
                ny = max(0.0, min(1.0, self.cursor_norm[1] + dy * gain))
                self.cursor_norm = (nx, ny)
                sdx, sdy = self.mapper.screen_delta(dx, dy, gain)
                self.mouse.move_by(sdx, sdy)
            else:
                nx, ny = self.mapper.apply_orientation(event.norm_x, event.norm_y)
                self.cursor_norm = self.mapper.clamp_norm(nx, ny)
                sx, sy = self.mapper.to_screen(event.norm_x, event.norm_y)
                self.mouse.move_to(sx, sy)

        elif et == EventType.TAP:
            self.click_count += 1
            self.last_action = "Left Click"
            self.mouse.click_left(1)

        elif et == EventType.DOUBLE_TAP:
            self.click_count += 1
            self.last_action = "Double Click"
            self.mouse.click_left(2)

        elif et == EventType.LONG_PRESS:
            self.last_action = "Right Click"
            self.mouse.click_right()

        elif et == EventType.DRAG_START:
            self.is_dragging = True
            self.last_action = "Drag Start"
            self.mouse.press_left()

        elif et in (EventType.DRAG_END, EventType.TOUCH_UP):
            if self.is_dragging:
                self.is_dragging = False
                self.last_action = "Drag End"
                self.mouse.release_left()

        elif et == EventType.EMERGENCY_STOP:
            self.is_dragging = False
            self.mouse.release_all()
            self.last_action = "Paused (Safe)"

    def scroll(self, dx_norm: float, dy_norm: float) -> None:
        sx = dx_norm * self.settings.scroll_sensitivity
        sy = -dy_norm * self.settings.scroll_sensitivity
        self.scroll_offset = (self.scroll_offset[0] + sx, self.scroll_offset[1] + sy)
        self.mouse.scroll(sx, sy)
        self.last_action = "Scroll"
