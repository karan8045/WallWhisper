"""Thread-safe global application state manager."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Callable

from wallwhisper.core.config import AppMode, InteractionMode


@dataclass
class RuntimeStatus:
    app_mode: AppMode = AppMode.HOME
    interaction_mode: InteractionMode = InteractionMode.PINCH
    paused: bool = False
    system_control_enabled: bool = False
    camera_active: bool = False
    camera_name: str = "None"
    synthetic_mode: bool = False
    mic_active: bool = False
    hands_detected: int = 0
    active_surface_id: str | None = None
    active_surface_name: str = "Uncalibrated"
    calibrated: bool = False
    drift_warning: bool = False
    emergency_reason: str = ""
    last_error: str = ""
    updated_at: float = field(default_factory=time.monotonic)


class StateManager:
    """Centralized runtime status shared between engine threads and UI."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._status = RuntimeStatus()
        self._listeners: list[Callable[[RuntimeStatus], None]] = []

    def snapshot(self) -> RuntimeStatus:
        with self._lock:
            return RuntimeStatus(**self._status.__dict__)

    def update(self, **kwargs: object) -> RuntimeStatus:
        with self._lock:
            for key, value in kwargs.items():
                if hasattr(self._status, key):
                    setattr(self._status, key, value)
            self._status.updated_at = time.monotonic()
            snap = RuntimeStatus(**self._status.__dict__)
            listeners = list(self._listeners)
        for listener in listeners:
            try:
                listener(snap)
            except Exception:
                pass
        return snap

    def add_listener(self, listener: Callable[[RuntimeStatus], None]) -> Callable[[], None]:
        with self._lock:
            self._listeners.append(listener)

        def remove() -> None:
            with self._lock:
                if listener in self._listeners:
                    self._listeners.remove(listener)

        return remove
