"""Real-time performance monitoring (camera FPS, inference FPS, latency, jitter, CPU/RAM)."""

from __future__ import annotations

import math
import time
from collections import deque
from dataclasses import dataclass

import psutil


@dataclass(frozen=True)
class PerformanceSnapshot:
    camera_fps: float
    inference_fps: float
    processing_latency_ms: float
    dropped_frames: int
    cpu_percent: float
    memory_mb: float
    hand_confidence: float
    contact_confidence: float
    cursor_jitter_norm: float
    active_method: str


class PerformanceMonitor:
    """Tracks honest software-level metrics (clearly separated from camera-to-display latency)."""

    def __init__(self, window: int = 60) -> None:
        self._proc = psutil.Process()
        self._inf_times: deque[float] = deque(maxlen=window)
        self._latencies_ms: deque[float] = deque(maxlen=window)
        self._positions: deque[tuple[float, float]] = deque(maxlen=20)
        self._hand_conf = 0.0
        self._contact_conf = 0.0
        self._active_method = "none"
        self._last_cpu_time = 0.0
        self._cached_cpu = 0.0

    def record_inference(
        self,
        processing_ms: float,
        hand_conf: float,
        contact_conf: float,
        method: str,
        cursor_xy: tuple[float, float] | None = None,
    ) -> None:
        self._inf_times.append(time.monotonic())
        self._latencies_ms.append(processing_ms)
        self._hand_conf = hand_conf
        self._contact_conf = contact_conf
        self._active_method = method
        if cursor_xy is not None:
            self._positions.append(cursor_xy)

    def _compute_fps(self) -> float:
        if len(self._inf_times) < 2:
            return 0.0
        span = self._inf_times[-1] - self._inf_times[0]
        return (len(self._inf_times) - 1) / span if span > 1e-4 else 0.0

    def _compute_jitter(self) -> float:
        if len(self._positions) < 4:
            return 0.0
        pts = list(self._positions)
        diffs = [math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]) for i in range(1, len(pts))]
        mean_d = sum(diffs) / len(diffs)
        return math.sqrt(sum((d - mean_d) ** 2 for d in diffs) / len(diffs))

    def snapshot(self, camera_fps: float, dropped_frames: int) -> PerformanceSnapshot:
        now = time.monotonic()
        if now - self._last_cpu_time >= 0.75:
            self._cached_cpu = float(self._proc.cpu_percent(interval=None))
            self._last_cpu_time = now
        mem_mb = float(self._proc.memory_info().rss / (1024 * 1024))
        avg_lat = sum(self._latencies_ms) / len(self._latencies_ms) if self._latencies_ms else 0.0
        return PerformanceSnapshot(
            camera_fps=camera_fps,
            inference_fps=self._compute_fps(),
            processing_latency_ms=avg_lat,
            dropped_frames=dropped_frames,
            cpu_percent=self._cached_cpu,
            memory_mb=mem_mb,
            hand_confidence=self._hand_conf,
            contact_confidence=self._contact_conf,
            cursor_jitter_norm=self._compute_jitter(),
            active_method=self._active_method,
        )
