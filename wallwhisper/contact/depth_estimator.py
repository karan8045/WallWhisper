"""Calibrated relative-depth estimator using user touch vs hover reference samples."""

from __future__ import annotations

import math
from dataclasses import dataclass

from wallwhisper.contact.base_detector import ContactContext, ContactEvidence


@dataclass
class DepthSample:
    surface_xy: tuple[float, float]
    index_rel_z: float
    index_curl: float
    scale: float
    is_touch: bool


class CalibratedDepthEstimator:
    """Estimates relative contact likelihood from hand-normalized local calibration samples.

    Explicitly never assumes a universal z threshold — falls back to low confidence
    until the user records touch and hover samples on the calibrated surface.
    """

    name = "depth"

    def __init__(self, k_neighbors: int = 5) -> None:
        self.k_neighbors = k_neighbors
        self._samples: list[DepthSample] = []

    @property
    def is_calibrated(self) -> bool:
        has_touch = any(s.is_touch for s in self._samples)
        has_hover = any(not s.is_touch for s in self._samples)
        return has_touch and has_hover and len(self._samples) >= 6

    def add_sample(
        self,
        surface_xy: tuple[float, float],
        index_rel_z: float,
        index_curl: float,
        scale: float,
        is_touch: bool,
    ) -> None:
        self._samples.append(DepthSample(surface_xy, index_rel_z, index_curl, scale, is_touch))

    def clear_samples(self) -> None:
        self._samples.clear()

    def export_samples(self) -> list[dict[str, object]]:
        return [
            {
                "surface_xy": list(s.surface_xy),
                "index_rel_z": s.index_rel_z,
                "index_curl": s.index_curl,
                "scale": s.scale,
                "is_touch": s.is_touch,
            }
            for s in self._samples
        ]

    def load_samples(self, items: list[dict[str, object]]) -> None:
        self._samples.clear()
        for item in items:
            xy = item["surface_xy"]
            self._samples.append(
                DepthSample(
                    surface_xy=(float(xy[0]), float(xy[1])),  # type: ignore[index]
                    index_rel_z=float(item["index_rel_z"]),  # type: ignore[arg-type]
                    index_curl=float(item["index_curl"]),  # type: ignore[arg-type]
                    scale=float(item["scale"]),  # type: ignore[arg-type]
                    is_touch=bool(item["is_touch"]),
                )
            )

    def estimate(self, ctx: ContactContext) -> ContactEvidence:
        if not self.is_calibrated:
            return ContactEvidence(
                detector_name=self.name,
                score=0.0,
                confidence=0.0,
                available=False,
                details={"reason": "uncalibrated"},
            )

        f = ctx.hand.features
        sx, sy = ctx.surface_xy
        # Weighted kNN across spatial + relative depth + scale features
        scored: list[tuple[float, bool]] = []
        for s in self._samples:
            d_spatial = math.hypot(sx - s.surface_xy[0], sy - s.surface_xy[1])
            d_z = abs(f.index_rel_z - s.index_rel_z) * 2.4
            d_curl = abs(f.index_curl - s.index_curl) * 1.1
            d_scale = abs(f.scale - s.scale) * 1.5
            dist = d_spatial * 0.65 + d_z + d_curl + d_scale
            scored.append((dist, s.is_touch))

        scored.sort(key=lambda item: item[0])
        top = scored[: min(self.k_neighbors, len(scored))]
        w_touch = 0.0
        w_total = 0.0
        for dist, is_touch in top:
            w = 1.0 / (dist + 0.05)
            w_total += w
            if is_touch:
                w_touch += w
        prob = w_touch / max(w_total, 1e-6)
        min_dist = top[0][0]
        conf = max(0.2, min(0.9, 1.0 / (1.0 + min_dist * 2.2)))
        return ContactEvidence(
            detector_name=self.name,
            score=prob,
            confidence=conf,
            available=True,
            details={"nearest_dist": min_dist, "samples": len(self._samples)},
        )

    def reset(self) -> None:
        pass
