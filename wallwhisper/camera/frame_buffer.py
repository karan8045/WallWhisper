"""Thread-safe single-slot latest-frame buffer to eliminate latency buildup."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class CapturedFrame:
    frame: Any  # numpy ndarray (BGR uint8)
    timestamp: float
    sequence: int
    width: int
    height: int
    synthetic: bool = False


class LatestFrameBuffer:
    """Stores only the most recent frame; slow consumers drop stale frames cleanly."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._cond = threading.Condition(self._lock)
        self._latest: CapturedFrame | None = None
        self._sequence = 0
        self._consumed_sequence = 0
        self._dropped_frames = 0

    def push(self, frame: Any, timestamp: float | None = None, synthetic: bool = False) -> int:
        ts = time.monotonic() if timestamp is None else timestamp
        h, w = int(frame.shape[0]), int(frame.shape[1])
        with self._cond:
            if self._latest is not None and self._latest.sequence > self._consumed_sequence:
                self._dropped_frames += 1
            self._sequence += 1
            self._latest = CapturedFrame(
                frame=frame,
                timestamp=ts,
                sequence=self._sequence,
                width=w,
                height=h,
                synthetic=synthetic,
            )
            self._cond.notify_all()
            return self._sequence

    def get_latest(self, wait_timeout: float = 0.0, only_new: bool = True) -> CapturedFrame | None:
        with self._cond:
            if only_new and wait_timeout > 0.0:
                deadline = time.monotonic() + wait_timeout
                while self._latest is None or self._latest.sequence <= self._consumed_sequence:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        return None
                    self._cond.wait(timeout=remaining)
            if self._latest is None:
                return None
            if only_new and self._latest.sequence <= self._consumed_sequence:
                return None
            self._consumed_sequence = self._latest.sequence
            return self._latest

    @property
    def dropped_frames(self) -> int:
        with self._lock:
            return self._dropped_frames

    def clear(self) -> None:
        with self._cond:
            self._latest = None
            self._cond.notify_all()
