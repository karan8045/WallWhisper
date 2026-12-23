"""Dynamic trajectory gesture recognition (swipes, circle, rotation) + DTW matching."""

from __future__ import annotations

import math
from collections import deque

import numpy as np


def dtw_distance(seq_a: np.ndarray, seq_b: np.ndarray) -> float:
    """Normalized Dynamic Time Warping distance between two 2D trajectories."""
    n, m = len(seq_a), len(seq_b)
    if n == 0 or m == 0:
        return float("inf")
    dp = np.full((n + 1, m + 1), np.inf, dtype=np.float64)
    dp[0, 0] = 0.0
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            cost = float(np.linalg.norm(seq_a[i - 1] - seq_b[j - 1]))
            dp[i, j] = cost + min(dp[i - 1, j], dp[i, j - 1], dp[i - 1, j - 1])
    return float(dp[n, m] / (n + m))


def normalize_trajectory(points: list[tuple[float, float]]) -> np.ndarray:
    """Translate trajectory to origin and scale by bounding box diagonal."""
    if len(points) < 2:
        return np.zeros((0, 2), dtype=np.float64)
    arr = np.asarray(points, dtype=np.float64)
    arr = arr - arr[0]
    span = float(np.max(np.linalg.norm(arr, axis=1)))
    if span > 1e-5:
        arr = arr / span
    return arr


class DynamicGestureDetector:
    """Detects swipe left/right/up/down, circle, and two-finger rotation."""

    def __init__(self, swipe_dist: float = 0.16, swipe_window_s: float = 0.45, cooldown_s: float = 0.55) -> None:
        self.swipe_dist = swipe_dist
        self.swipe_window_s = swipe_window_s
        self.cooldown_s = cooldown_s
        self._paths: dict[int, deque[tuple[float, float, float]]] = {}
        self._last_fire: dict[int, float] = {}
        self._prev_pair_angle: float | None = None

    def update(self, hand_id: int, xy: tuple[float, float], timestamp: float) -> tuple[str, float] | None:
        path = self._paths.setdefault(hand_id, deque(maxlen=40))
        path.append((timestamp, xy[0], xy[1]))
        # Trim old points
        while path and (timestamp - path[0][0]) > self.swipe_window_s:
            path.popleft()

        if len(path) < 6:
            return None
        if timestamp - self._last_fire.get(hand_id, -10.0) < self.cooldown_s:
            return None

        t0, x0, y0 = path[0]
        _, x1, y1 = path[-1]
        dx = x1 - x0
        dy = y1 - y0
        dist = math.hypot(dx, dy)

        # Check swipe
        if dist >= self.swipe_dist and (timestamp - t0) <= self.swipe_window_s:
            self._last_fire[hand_id] = timestamp
            path.clear()
            if abs(dx) > abs(dy):
                return ("swipe_right" if dx > 0 else "swipe_left", min(0.95, dist / 0.25))
            return ("swipe_down" if dy > 0 else "swipe_up", min(0.95, dist / 0.25))

        # Check circular loop (small start-end distance, large total path length)
        if len(path) >= 14:
            total_len = sum(
                math.hypot(path[i][1] - path[i - 1][1], path[i][2] - path[i - 1][2])
                for i in range(1, len(path))
            )
            if total_len > 0.36 and dist < total_len * 0.28:
                self._last_fire[hand_id] = timestamp
                path.clear()
                return ("circle", 0.80)
        return None

    def update_two_finger_rotation(self, p1: tuple[float, float], p2: tuple[float, float]) -> float:
        """Return incremental rotation angle in degrees between two fingertips."""
        angle = math.degrees(math.atan2(p2[1] - p1[1], p2[0] - p1[0]))
        if self._prev_pair_angle is None:
            self._prev_pair_angle = angle
            return 0.0
        delta = angle - self._prev_pair_angle
        while delta > 180.0:
            delta -= 360.0
        while delta < -180.0:
            delta += 360.0
        self._prev_pair_angle = angle
        return delta

    def reset(self) -> None:
        self._paths.clear()
        self._last_fire.clear()
        self._prev_pair_angle = None
