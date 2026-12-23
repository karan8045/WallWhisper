"""Optional ArUco fiducial marker detection and printable marker generation."""

from __future__ import annotations

import logging
from pathlib import Path

import cv2
import numpy as np

logger = logging.getLogger(__name__)


class MarkerTracker:
    """Detects ArUco DICT_4X4_50 markers for automatic corner calibration & drift tracking."""

    def __init__(self, corner_ids: tuple[int, int, int, int] = (0, 1, 2, 3)) -> None:
        self.corner_ids = corner_ids
        self._available = hasattr(cv2, "aruco")
        self._detector = None
        self._dictionary = None
        if self._available:
            try:
                self._dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
                if hasattr(cv2.aruco, "ArucoDetector"):
                    params = cv2.aruco.DetectorParameters()
                    self._detector = cv2.aruco.ArucoDetector(self._dictionary, params)
            except Exception:
                logger.exception("Failed to initialize ArUco detector.")
                self._available = False

    @property
    def available(self) -> bool:
        return self._available

    def detect_markers(self, frame_bgr: np.ndarray) -> dict[int, tuple[float, float]]:
        """Return mapping {marker_id: (norm_cx, norm_cy)} for detected markers."""
        if not self._available or self._dictionary is None:
            return {}
        h, w = frame_bgr.shape[:2]
        gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
        if self._detector is not None:
            corners, ids, _ = self._detector.detectMarkers(gray)
        else:
            corners, ids, _ = cv2.aruco.detectMarkers(gray, self._dictionary)  # type: ignore[attr-defined]
        if ids is None or len(ids) == 0:
            return {}
        found: dict[int, tuple[float, float]] = {}
        for c, mid in zip(corners, ids.flatten()):
            pts = c.reshape(4, 2)
            cx = float(pts[:, 0].mean() / w)
            cy = float(pts[:, 1].mean() / h)
            found[int(mid)] = (cx, cy)
        return found

    def detect_surface_corners(self, frame_bgr: np.ndarray) -> list[tuple[float, float]] | None:
        """Return 4 normalized surface corners if all 4 configured marker IDs are visible."""
        found = self.detect_markers(frame_bgr)
        if all(mid in found for mid in self.corner_ids):
            return [found[mid] for mid in self.corner_ids]
        return None

    def generate_marker_sheet(self, output_path: Path, marker_px: int = 240) -> Path | None:
        """Generate a printable 2x2 sheet containing corner ArUco markers 0..3."""
        if not self._available or self._dictionary is None:
            return None
        pad = 60
        canvas_w = marker_px * 2 + pad * 3
        canvas_h = marker_px * 2 + pad * 3
        sheet = np.full((canvas_h, canvas_w), 255, dtype=np.uint8)
        positions = [
            (pad, pad),
            (pad * 2 + marker_px, pad),
            (pad, pad * 2 + marker_px),
            (pad * 2 + marker_px, pad * 2 + marker_px),
        ]
        labels = ["TL (ID 0)", "TR (ID 1)", "BR (ID 2)", "BL (ID 3)"]
        for mid, (x, y), label in zip(self.corner_ids, positions, labels):
            img = np.zeros((marker_px, marker_px), dtype=np.uint8)
            cv2.aruco.generateImageMarker(self._dictionary, mid, marker_px, img, 1)
            sheet[y : y + marker_px, x : x + marker_px] = img
            cv2.putText(sheet, label, (x, y + marker_px + 28), cv2.FONT_HERSHEY_SIMPLEX, 0.7, 0, 2)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(output_path), sheet)
        return output_path
