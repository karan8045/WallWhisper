"""Corner geometry validation and OpenCV perspective homography calculation."""

from __future__ import annotations

import math
from dataclasses import dataclass

import cv2
import numpy as np


@dataclass(frozen=True)
class ValidationResult:
    valid: bool
    reason: str = ""
    area: float = 0.0
    condition_number: float = 1.0


def _cross2(o: tuple[float, float], a: tuple[float, float], b: tuple[float, float]) -> float:
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def _segments_intersect(
    p1: tuple[float, float],
    p2: tuple[float, float],
    p3: tuple[float, float],
    p4: tuple[float, float],
) -> bool:
    def on_seg(p: tuple[float, float], q: tuple[float, float], r: tuple[float, float]) -> bool:
        return min(p[0], r[0]) <= q[0] <= max(p[0], r[0]) and min(p[1], r[1]) <= q[1] <= max(p[1], r[1])

    d1 = _cross2(p3, p4, p1)
    d2 = _cross2(p3, p4, p2)
    d3 = _cross2(p1, p2, p3)
    d4 = _cross2(p1, p2, p4)
    if ((d1 > 0 and d2 < 0) or (d1 < 0 and d2 > 0)) and ((d3 > 0 and d4 < 0) or (d3 < 0 and d4 > 0)):
        return True
    if d1 == 0 and on_seg(p3, p1, p4):
        return True
    if d2 == 0 and on_seg(p3, p2, p4):
        return True
    if d3 == 0 and on_seg(p1, p3, p2):
        return True
    if d4 == 0 and on_seg(p1, p4, p2):
        return True
    return False


def polygon_area(corners: list[tuple[float, float]]) -> float:
    n = len(corners)
    area = 0.0
    for i in range(n):
        x1, y1 = corners[i]
        x2, y2 = corners[(i + 1) % n]
        area += x1 * y2 - x2 * y1
    return abs(area) * 0.5


def validate_quad(
    corners: list[tuple[float, float]],
    min_area: float = 0.005,
    max_condition: float = 2500.0,
) -> ValidationResult:
    """Validate 4 ordered normalized corners (TL, TR, BR, BL)."""
    if len(corners) != 4:
        return ValidationResult(False, "Exactly 4 corners are required.")

    for i, (x, y) in enumerate(corners):
        if not (math.isfinite(x) and math.isfinite(y)):
            return ValidationResult(False, f"Corner {i} contains non-finite coordinates.")

    # Self-intersection check (opposite edges)
    if _segments_intersect(corners[0], corners[1], corners[2], corners[3]):
        return ValidationResult(False, "Corners form a self-intersecting quadrilateral.")
    if _segments_intersect(corners[1], corners[2], corners[3], corners[0]):
        return ValidationResult(False, "Corners form a self-intersecting quadrilateral.")

    # Convexity check
    signs: list[int] = []
    for i in range(4):
        c = _cross2(corners[i], corners[(i + 1) % 4], corners[(i + 2) % 4])
        if abs(c) < 1e-8:
            return ValidationResult(False, "Degenerate geometry: three corners are nearly collinear.")
        signs.append(1 if c > 0 else -1)
    if not all(s == signs[0] for s in signs):
        return ValidationResult(False, "Corners must form a convex quadrilateral.")

    area = polygon_area(corners)
    if area < min_area:
        return ValidationResult(False, f"Selected surface area ({area:.4f}) is too small.")

    # Estimate conditioning of homography
    H = compute_homography(corners)
    cond = float(np.linalg.cond(H))
    if not math.isfinite(cond) or cond > max_condition:
        return ValidationResult(
            False,
            f"Extreme perspective distortion detected (condition={cond:.1f}). Reposition camera or corners.",
            area=area,
            condition_number=cond,
        )

    return ValidationResult(True, "OK", area=area, condition_number=cond)


def compute_homography(
    corners: list[tuple[float, float]],
    extra_target_pts: list[tuple[float, float]] | None = None,
) -> np.ndarray:
    """Compute 3x3 homography mapping surface quad -> unit square [0, 1]²."""
    src = np.asarray(corners, dtype=np.float32)
    dst = np.asarray(
        extra_target_pts or [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)],
        dtype=np.float32,
    )
    if len(src) == 4 and len(dst) == 4:
        return cv2.getPerspectiveTransform(src, dst)
    H, _ = cv2.findHomography(src, dst, cv2.RANSAC, 0.01)
    if H is None:
        raise ValueError("Unable to compute homography from correspondences.")
    return H


def project_point(H: np.ndarray, point: tuple[float, float]) -> tuple[float, float]:
    """Project a 2D point through homography matrix H."""
    vec = np.array([[[point[0], point[1]]]], dtype=np.float32)
    out = cv2.perspectiveTransform(vec, H.astype(np.float32))
    return (float(out[0, 0, 0]), float(out[0, 0, 1]))


def warp_frame(frame: np.ndarray, norm_corners: list[tuple[float, float]], size: tuple[int, int]) -> np.ndarray:
    """Warp the calibrated region of a camera frame to a flat rectangular image."""
    h, w = frame.shape[:2]
    src = np.asarray([(x * w, y * h) for x, y in norm_corners], dtype=np.float32)
    out_w, out_h = size
    dst = np.asarray([[0, 0], [out_w, 0], [out_w, out_h], [0, out_h]], dtype=np.float32)
    M = cv2.getPerspectiveTransform(src, dst)
    return cv2.warpPerspective(frame, M, (out_w, out_h))
