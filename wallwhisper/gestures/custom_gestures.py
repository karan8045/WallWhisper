"""Custom gesture definition models."""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from typing import Any


@dataclass
class CustomGestureDefinition:
    gesture_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = "Custom Gesture"
    kind: str = "static"  # "static" or "dynamic"
    action_id: str = "app.noop"
    action_args: dict[str, Any] = field(default_factory=dict)
    samples: list[list[float] | list[tuple[float, float]]] = field(default_factory=list)
    enabled: bool = True
    updated_at: float = field(default_factory=time.time)
