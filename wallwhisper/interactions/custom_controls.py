"""Programmable custom control panel models, hit testing, and safe JSON presets."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any

from wallwhisper.automation.action_registry import ActionRegistry


@dataclass
class ControlComponent:
    component_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    kind: str = "button"  # button | toggle | slider | dial | xy_pad | gesture_area | scroll_region
    label: str = "Button"
    x: float = 0.1
    y: float = 0.1
    w: float = 0.2
    h: float = 0.16
    action_id: str = "app.noop"
    action_args: dict[str, Any] = field(default_factory=dict)
    value: float = 0.0
    toggled: bool = False

    def contains(self, nx: float, ny: float) -> bool:
        return self.x <= nx <= self.x + self.w and self.y <= ny <= self.y + self.h

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.component_id,
            "kind": self.kind,
            "label": self.label,
            "x": self.x,
            "y": self.y,
            "w": self.w,
            "h": self.h,
            "action_id": self.action_id,
            "action_args": self.action_args,
            "value": self.value,
            "toggled": self.toggled,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ControlComponent":
        return cls(
            component_id=str(data.get("id", uuid.uuid4())),
            kind=str(data.get("kind", "button")),
            label=str(data.get("label", "Control")),
            x=float(data.get("x", 0.1)),
            y=float(data.get("y", 0.1)),
            w=float(data.get("w", 0.2)),
            h=float(data.get("h", 0.16)),
            action_id=str(data.get("action_id", "app.noop")),
            action_args=dict(data.get("action_args", {})),
            value=float(data.get("value", 0.0)),
            toggled=bool(data.get("toggled", False)),
        )


def preset_panel(name: str) -> list[ControlComponent]:
    n = name.lower()
    if n == "presentation":
        return [
            ControlComponent(kind="button", label="Prev Slide", x=0.06, y=0.22, w=0.27, h=0.38, action_id="key.left"),
            ControlComponent(kind="button", label="Next Slide", x=0.365, y=0.22, w=0.27, h=0.38, action_id="key.right"),
            ControlComponent(kind="button", label="Exit", x=0.67, y=0.22, w=0.27, h=0.38, action_id="key.escape"),
        ]
    if n == "video":
        return [
            ControlComponent(kind="button", label="Cut", x=0.05, y=0.14, w=0.28, h=0.32, action_id="app.noop"),
            ControlComponent(kind="button", label="Undo", x=0.36, y=0.14, w=0.28, h=0.32, action_id="app.noop"),
            ControlComponent(kind="button", label="Play / Pause", x=0.67, y=0.14, w=0.28, h=0.32, action_id="media.play_pause"),
            ControlComponent(kind="slider", label="Timeline", x=0.05, y=0.58, w=0.90, h=0.18, action_id="app.noop", value=0.35),
        ]
    return [
        ControlComponent(kind="button", label="Focus Timer", x=0.06, y=0.16, w=0.26, h=0.30, action_id="app.noop"),
        ControlComponent(kind="toggle", label="Mute Audio", x=0.37, y=0.16, w=0.26, h=0.30, action_id="media.mute"),
        ControlComponent(kind="slider", label="Volume", x=0.06, y=0.58, w=0.88, h=0.20, action_id="media.volume_set", value=0.7),
    ]


class CustomControlPanelEngine:
    """Computes slider/dial/XY values and executes allowlisted actions on interaction."""

    def __init__(self, registry: ActionRegistry) -> None:
        self.registry = registry
        self.components: list[ControlComponent] = preset_panel("productivity")
        self.last_triggered: str = "Ready"

    def interact(self, norm_x: float, norm_y: float, execute_action: bool = True) -> ControlComponent | None:
        for comp in reversed(self.components):
            if not comp.contains(norm_x, norm_y):
                continue
            if comp.kind == "slider":
                comp.value = max(0.0, min(1.0, (norm_x - comp.x) / max(comp.w, 1e-4)))
                self.last_triggered = f"{comp.label}: {int(comp.value * 100)}%"
            elif comp.kind == "toggle":
                comp.toggled = not comp.toggled
                comp.value = 1.0 if comp.toggled else 0.0
                self.last_triggered = f"{comp.label}: {'ON' if comp.toggled else 'OFF'}"
            elif comp.kind == "xy_pad":
                vx = max(0.0, min(1.0, (norm_x - comp.x) / max(comp.w, 1e-4)))
                vy = max(0.0, min(1.0, (norm_y - comp.y) / max(comp.h, 1e-4)))
                comp.value = vx
                self.last_triggered = f"{comp.label}: ({vx:.2f}, {vy:.2f})"
            else:
                self.last_triggered = f"Triggered: {comp.label}"
            if execute_action and comp.action_id:
                args = dict(comp.action_args)
                args["value"] = comp.value
                self.registry.execute(comp.action_id, args)
            return comp
        return None
