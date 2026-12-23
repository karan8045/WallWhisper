"""Persistent hand identity tracker preventing ID swaps during hand crossings."""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass
class _IdentitySlot:
    hand_id: int
    handedness: str
    wrist: tuple[float, float]
    velocity: tuple[float, float]
    last_seen: float


class HandIdentityTracker:
    """Assigns stable integer IDs using predicted wrist position + handedness affinity."""

    def __init__(self, max_distance: float = 0.28, timeout_s: float = 0.9) -> None:
        self.max_distance = max_distance
        self.timeout_s = timeout_s
        self._next_id = 1
        self._slots: dict[int, _IdentitySlot] = {}

    def reset(self) -> None:
        self._slots.clear()
        self._next_id = 1

    def assign(
        self,
        detections: list[tuple[tuple[float, float], str]],
        timestamp: float,
    ) -> list[int]:
        """Match detected (wrist_xy, handedness) pairs to persistent hand IDs."""
        # Purge stale slots
        stale = [hid for hid, slot in self._slots.items() if timestamp - slot.last_seen > self.timeout_s]
        for hid in stale:
            del self._slots[hid]

        if not detections:
            return []

        slot_ids = list(self._slots.keys())
        # Compute cost matrix
        costs: list[tuple[float, int, int]] = []
        for det_idx, (wrist, handedness) in enumerate(detections):
            for hid in slot_ids:
                slot = self._slots[hid]
                dt = max(0.0, min(0.25, timestamp - slot.last_seen))
                pred_x = slot.wrist[0] + slot.velocity[0] * dt
                pred_y = slot.wrist[1] + slot.velocity[1] * dt
                dist = math.hypot(wrist[0] - pred_x, wrist[1] - pred_y)
                penalty = 0.0 if (slot.handedness == handedness or handedness == "Unknown") else 0.14
                costs.append((dist + penalty, det_idx, hid))

        costs.sort(key=lambda item: item[0])
        assigned_det: dict[int, int] = {}
        used_ids: set[int] = set()

        for cost, det_idx, hid in costs:
            if det_idx in assigned_det or hid in used_ids:
                continue
            if cost <= self.max_distance:
                assigned_det[det_idx] = hid
                used_ids.add(hid)

        result: list[int] = []
        for det_idx, (wrist, handedness) in enumerate(detections):
            hid = assigned_det.get(det_idx)
            if hid is None:
                hid = self._next_id
                self._next_id += 1
                self._slots[hid] = _IdentitySlot(
                    hand_id=hid,
                    handedness=handedness,
                    wrist=wrist,
                    velocity=(0.0, 0.0),
                    last_seen=timestamp,
                )
            else:
                slot = self._slots[hid]
                dt = max(1e-3, timestamp - slot.last_seen)
                vx = 0.6 * slot.velocity[0] + 0.4 * ((wrist[0] - slot.wrist[0]) / dt)
                vy = 0.6 * slot.velocity[1] + 0.4 * ((wrist[1] - slot.wrist[1]) / dt)
                slot.wrist = wrist
                slot.velocity = (vx, vy)
                slot.handedness = handedness if handedness != "Unknown" else slot.handedness
                slot.last_seen = timestamp
            result.append(hid)
        return result
