"""Drift detection and automatic recalibration via ArUco markers and ORB + RANSAC."""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from wallwhisper.vision.marker_tracker import MarkerTracker


@dataclass(frozen=True)
class DriftReport:
    drifted: bool
    confidence: float
    mean_shift_norm: float
    method: str
    updated_corners: list[tuple[float, float]] | None = None


class AutoRecalibrator:
    """Monitors surface stability and updates corners safely when evidence is strong."""

    def __init__(self, drift_threshold: float = 0.025, min_inliers: int = 18) -> None:
        self.drift_threshold = drift_threshold
        self.min_inliers = min_inliers
        self._marker_tracker = MarkerTracker()
        self._orb = cv2.ORB_create(nfeatures=500)
        self._matcher = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
        self._ref_gray: np.ndarray | None = None
        self._ref_kp: list[cv2.KeyPoint] = []
        self._ref_desc: np.ndarray | None = None
        self._ref_corners: list[tuple[float, float]] | None = None

    def set_reference(self, frame_bgr: np.ndarray, corners: list[tuple[float, float]]) -> None:
        gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
        kp, desc = self._orb.detectAndCompute(gray, None)
        self._ref_gray = gray
        self._ref_kp = list(kp) if kp is not None else []
        self._ref_desc = desc
        self._ref_corners = list(corners)

    def check(self, frame_bgr: np.ndarray) -> DriftReport:
        if self._ref_corners is None:
            return DriftReport(False, 0.0, 0.0, "none")

        # Prefer ArUco markers if all 4 are visible
        marker_corners = self._marker_tracker.detect_surface_corners(frame_bgr)
        if marker_corners is not None:
            shift = float(
                np.mean(
                    [
                        np.hypot(mc[0] - rc[0], mc[1] - rc[1])
                        for mc, rc in zip(marker_corners, self._ref_corners)
                    ]
                )
            )
            return DriftReport(
                drifted=shift > self.drift_threshold,
                confidence=0.95,
                mean_shift_norm=shift,
                method="aruco",
                updated_corners=marker_corners if shift > self.drift_threshold else None,
            )

        # Fallback to ORB feature matching + RANSAC homography
        if self._ref_desc is None or len(self._ref_kp) < self.min_inliers:
            return DriftReport(False, 0.0, 0.0, "insufficient_features")

        h, w = frame_bgr.shape[:2]
        gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
        kp, desc = self._orb.detectAndCompute(gray, None)
        if desc is None or kp is None or len(kp) < self.min_inliers:
            return DriftReport(False, 0.0, 0.0, "insufficient_features")

        matches = self._matcher.match(self._ref_desc, desc)
        if len(matches) < self.min_inliers:
            return DriftReport(False, 0.1, 0.0, "orb_low_matches")
        matches = sorted(matches, key=lambda m: m.distance)[:80]
        src_pts = np.float32([self._ref_kp[m.queryIdx].pt for m in matches]).reshape(-1, 1, 2)
        dst_pts = np.float32([kp[m.trainIdx].pt for m in matches]).reshape(-1, 1, 2)
        H, mask = cv2.findHomography(src_pts, dst_pts, cv2.RANSAC, 4.0)
        if H is None or mask is None:
            return DriftReport(False, 0.1, 0.0, "orb_no_homography")

        inliers = int(mask.sum())
        if inliers < self.min_inliers:
            return DriftReport(False, inliers / max(1, len(matches)), 0.0, "orb_low_inliers")

        ref_px = np.float32([(x * w, y * h) for x, y in self._ref_corners]).reshape(-1, 1, 2)
        warped = cv2.perspectiveTransform(ref_px, H).reshape(4, 2)
        updated = [(float(p[0] / w), float(p[1] / h)) for p in warped]
        shift = float(
            np.mean(
                [
                    np.hypot(uc[0] - rc[0], uc[1] - rc[1])
                    for uc, rc in zip(updated, self._ref_corners)
                ]
            )
        )
        conf = min(0.95, inliers / max(1, len(matches)))
        return DriftReport(
            drifted=shift > self.drift_threshold,
            confidence=conf,
            mean_shift_norm=shift,
            method="orb_ransac",
            updated_corners=updated if (shift > self.drift_threshold and conf >= 0.55) else None,
        )
