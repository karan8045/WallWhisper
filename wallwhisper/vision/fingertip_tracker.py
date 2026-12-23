"""Per-hand fingertip kinematics tracker (position, velocity, acceleration, direction)."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from wallwhisper.vision.landmark_features import FINGERTIP_INDICES


@dataclass
class TipState:
    finger_id: int
    position: tuple[float, float, float]
    velocity: tuple[float, float, float] = (0.0, 0.0, 0.0)
    acceleration: tuple[float, float, float] = (0.0, 0.0, 0.0)
    speed: float = 0.0
    direction_deg: float = 0.0
    timestamp: float = 0.0


@dataclass
class _TipHistory:
    pos: tuple[float, float, float]
    vel: tuple[float, float, float]
    t: float
    trail: list[tuple[float, float]] = field(default_factory=list)


class FingertipTracker:
    """Computes timestamp-accurate fingertip velocity, acceleration, and short trails."""

    def __init__(self, max_trail: int = 24) -> None:
        self.max_trail = max_trail
        self._history: dict[tuple[int, int], _TipHistory] = {}

    def update(
        self,
        hand_id: int,
        landmarks: list[tuple[float, float, float]],
        timestamp: float,
    ) -> dict[int, TipState]:
        states: dict[int, TipState] = {}
        for fid in FINGERTIP_INDICES:
            pos = landmarks[fid]
            key = (hand_id, fid)
            prev = self._history.get(key)
            if prev is None or timestamp <= prev.t:
                self._history[key] = _TipHistory(
                    pos=pos,
                    vel=(0.0, 0.0, 0.0),
                    t=timestamp,
                    trail=[(pos[0], pos[1])],
                )
                states[fid] = TipState(finger_id=fid, position=pos, timestamp=timestamp)
                continue

            dt = max(1e-3, timestamp - prev.t)
            vx = (pos[0] - prev.pos[0]) / dt
            vy = (pos[1] - prev.pos[1]) / dt
            vz = (pos[2] - prev.pos[2]) / dt
            ax = (vx - prev.vel[0]) / dt
            ay = (vy - prev.vel[1]) / dt
            az = (vz - prev.vel[2]) / dt
            speed = math.hypot(vx, vy)
            direction = math.degrees(math.atan2(vy, vx)) if speed > 1e-4 else 0.0

            prev.pos = pos
            prev.vel = (vx, vy, vz)
            prev.t = timestamp
            prev.trail.append((pos[0], pos[1]))
            if len(prev.trail) > self.max_trail:
                prev.trail.pop(0)

            states[fid] = TipState(
                finger_id=fid,
                position=pos,
                velocity=(vx, vy, vz),
                acceleration=(ax, ay, az),
                speed=speed,
                direction_deg=direction,
                timestamp=timestamp,
            )
        return states

    def get_trail(self, hand_id: int, finger_id: int = 8) -> list[tuple[float, float]]:
        hist = self._history.get((hand_id, finger_id))
        return list(hist.trail) if hist else []

    def prune_missing(self, active_hand_ids: set[int]) -> None:
        stale = [k for k in self._history if k[0] not in active_hand_ids]
        for k in stale:
            del self._history[k]

    def clear(self) -> None:
        self._history.clear()
