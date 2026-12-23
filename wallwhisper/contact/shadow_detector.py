"""Optional visual surface cue detector analyzing fingertip shadow proximity and contrast."""

from __future__ import annotations

import cv2
import numpy as np

from wallwhisper.contact.base_detector import ContactContext, ContactEvidence
from wallwhisper.vision.landmark_features import INDEX_TIP


class ShadowCueDetector:
    """Measures local brightness drop around the fingertip; auto-attenuates in poor lighting."""

    name = "shadow"

    def estimate(self, ctx: ContactContext) -> ContactEvidence:
        frame = ctx.frame_bgr
        if frame is None:
            return ContactEvidence(self.name, 0.0, 0.0, available=False)

        h, w = frame.shape[:2]
        tip = ctx.hand.filtered_landmarks[INDEX_TIP]
        cx = int(round(tip[0] * w))
        cy = int(round(tip[1] * h))
        r_inner = max(6, int(min(w, h) * 0.014))
        r_outer = r_inner * 3

        if cx - r_outer < 0 or cx + r_outer >= w or cy - r_outer < 0 or cy + r_outer >= h:
            return ContactEvidence(self.name, 0.0, 0.0, available=False)

        patch = frame[cy - r_outer : cy + r_outer, cx - r_outer : cx + r_outer]
        gray = cv2.cvtColor(patch, cv2.COLOR_BGR2GRAY).astype(np.float32)

        # Assess global patch contrast / lighting usability
        std = float(gray.std())
        if std < 5.0:
            return ContactEvidence(self.name, 0.0, 0.05, available=False, details={"reason": "low_contrast"})

        yy, xx = np.ogrid[: gray.shape[0], : gray.shape[1]]
        dist = np.sqrt((xx - r_outer) ** 2 + (yy - r_outer) ** 2)
        inner_mask = (dist >= r_inner * 0.6) & (dist <= r_inner * 1.5)
        outer_mask = (dist > r_inner * 1.8) & (dist <= r_outer)
        if not np.any(inner_mask) or not np.any(outer_mask):
            return ContactEvidence(self.name, 0.0, 0.0, available=False)

        inner_mean = float(gray[inner_mask].mean())
        outer_mean = float(gray[outer_mask].mean())
        # When fingertip touches a bright desk, soft cast shadow shrinks right next to the tip.
        delta = outer_mean - inner_mean
        score = max(0.0, min(1.0, (delta + 5.0) / 38.0))
        conf = max(0.1, min(0.45, std / 50.0))
        return ContactEvidence(
            detector_name=self.name,
            score=score,
            confidence=conf,
            available=True,
            details={"inner_mean": inner_mean, "outer_mean": outer_mean, "std": std},
        )

    def reset(self) -> None:
        pass
