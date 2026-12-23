"""Centralized thread-safe event bus and standardized interaction events."""

from __future__ import annotations

import logging
import threading
import time
from collections import defaultdict
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable

logger = logging.getLogger(__name__)


class EventType(str, Enum):
    POINTER_ENTER = "pointer_enter"
    POINTER_MOVE = "pointer_move"
    POINTER_LEAVE = "pointer_leave"
    TOUCH_DOWN = "touch_down"
    TOUCH_MOVE = "touch_move"
    TOUCH_UP = "touch_up"
    TAP = "tap"
    DOUBLE_TAP = "double_tap"
    LONG_PRESS = "long_press"
    DRAG_START = "drag_start"
    DRAG_MOVE = "drag_move"
    DRAG_END = "drag_end"
    SWIPE = "swipe"
    PINCH = "pinch"
    ZOOM = "zoom"
    ROTATE = "rotate"
    GESTURE = "gesture"
    STATE_CHANGE = "state_change"
    SURFACE_DRIFT = "surface_drift"
    EMERGENCY_STOP = "emergency_stop"
    CAMERA_STATUS = "camera_status"
    DIAGNOSTICS = "diagnostics"


@dataclass(frozen=True)
class InteractionEvent:
    """Standardized interaction event flowing through WallWhisper."""

    event_type: EventType
    timestamp: float = field(default_factory=time.monotonic)
    hand_id: int = -1
    finger_id: int = 8  # MediaPipe index fingertip by default
    surface_id: str = "default"
    norm_x: float = 0.0
    norm_y: float = 0.0
    confidence: float = 0.0
    method: str = "unknown"
    velocity: tuple[float, float] = (0.0, 0.0)
    metadata: dict[str, Any] = field(default_factory=dict)


Subscriber = Callable[[InteractionEvent], None]


class EventBus:
    """Thread-safe publish/subscribe bus with wildcard support."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._subscribers: dict[EventType | None, list[Subscriber]] = defaultdict(list)

    def subscribe(self, event_type: EventType | None, callback: Subscriber) -> Callable[[], None]:
        """Subscribe to a specific event type, or None for all events.

        Returns an unsubscribe callable.
        """
        with self._lock:
            if callback not in self._subscribers[event_type]:
                self._subscribers[event_type].append(callback)

        def unsubscribe() -> None:
            with self._lock:
                subs = self._subscribers.get(event_type)
                if subs and callback in subs:
                    subs.remove(callback)

        return unsubscribe

    def publish(self, event: InteractionEvent) -> None:
        """Deliver an event to matching subscribers safely without holding the lock."""
        with self._lock:
            targets = list(self._subscribers.get(event.event_type, ()))
            targets.extend(self._subscribers.get(None, ()))

        for callback in targets:
            try:
                callback(event)
            except Exception:
                logger.exception(
                    "Unhandled exception in EventBus subscriber %r for %s",
                    callback,
                    event.event_type.value,
                )

    def clear(self) -> None:
        """Remove all subscribers."""
        with self._lock:
            self._subscribers.clear()
