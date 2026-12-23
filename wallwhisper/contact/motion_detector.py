"""Timestamp-based motion tap detector tracking approach, deceleration, dwell, and withdrawal."""

from __future__ import annotations

import math
from collections import deque

from wallwhisper.contact.base_detector import ContactContext, ContactEvidence
from wallwhisper.vision.landmark_features import INDEX_TIP


class MotionTapDetector:
    """Detects surface tap kinematics using velocity deceleration and reversal."""

    name = "motion"

    def __init__(
        self,
        approach_speed_min: float = 0.22,
        decel_ratio_threshold: float = 0.45,
        tap_hold_window_s: float = 0.28,
    ) -> None:
        self.approach_speed_min = approach_speed_min
        self.decel_ratio_threshold = decel_ratio_threshold
        self.tap_hold_window_s = tap_hold_window_s
        self._history: dict[int, deque[tuple[float, float, float, float, float]]] = {}
        self._peak_approach_ts: dict[int, float] = {}
        self._peak_approach_vy: dict[int, float] = {}
        self._active_until: dict[int, float] = {}

    def estimate(self, ctx: ContactContext) -> ContactEvidence:
        tip = ctx.hand.tips.get(INDEX_TIP)
        if tip is None:
            return ContactEvidence(self.name, 0.0, 0.0, available=False)

        hid = ctx.hand.hand_id
        hist = self._history.setdefault(hid, deque(maxlen=24))
        vx, vy, vz = tip.velocity
        speed = math.hypot(vx, vy)
        hist.append((ctx.timestamp, tip.position[0], tip.position[1], vy, speed))

        # Track strong downward/surface-directed motion peak
        if vy > self.approach_speed_min or (vz < -self.approach_speed_min * 0.5):
            if ctx.timestamp - self._peak_approach_ts.get(hid, -10.0) > 0.35 or vy > self._peak_approach_vy.get(hid, 0.0):
                self._peak_approach_ts[hid] = ctx.timestamp
                self._peak_approach_vy[hid] = max(vy, abs(vz))

        peak_ts = self._peak_approach_ts.get(hid, -10.0)
        peak_v = self._peak_approach_vy.get(hid, 0.0)
        dt_since_peak = ctx.timestamp - peak_ts

        score = 0.0
        if 0.02 <= dt_since_peak <= self.tap_hold_window_s and peak_v > self.approach_speed_min:
            decel = max(0.0, 1.0 - (speed / max(peak_v, 1e-4)))
            if decel >= (1.0 - self.decel_ratio_threshold):
                score = min(1.0, 0.55 + 0.45 * decel)
                self._active_until[hid] = ctx.timestamp + 0.09
            elif vy < -self.approach_speed_min * 0.4:
                # Clear rebound/withdrawal shortly after peak
                score = 0.72

        if ctx.timestamp <= self._active_until.get(hid, -10.0):
            score = max(score, 0.68)

        # Stationary hover near surface gets modest baseline score
        if speed < 0.05 and score < 0.2:
            score = 0.15

        return ContactEvidence(
            detector_name=self.name,
            score=score,
            confidence=0.72 if len(hist) >= 4 else 0.3,
            available=True,
            details={"speed": speed, "vy": vy, "peak_v": peak_v},
        )

    def reset(self) -> None:
        self._history.clear()
        self._peak_approach_ts.clear()
        self._peak_approach_vy.clear()
        self._active_until.clear()
