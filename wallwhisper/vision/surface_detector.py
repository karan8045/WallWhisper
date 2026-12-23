"""Automatic planar rectangular surface boundary detection via OpenCV contours."""

from __future__ import annotations

import cv2
import numpy as np


def order_corners_clockwise(pts: np.ndarray) -> np.ndarray:
    """Order 4 points as Top-Left, Top-Right, Bottom-Right, Bottom-Left."""
    pts = np.asarray(pts, dtype=np.float32).reshape(4, 2)
    s = pts.sum(axis=1)
    diff = np.diff(pts, axis=1).reshape(4)
    ordered = np.zeros((4, 2), dtype=np.float32)
    ordered[0] = pts[np.argmin(s)]      # TL
    ordered[2] = pts[np.argmax(s)]      # BR
    ordered[1] = pts[np.argmin(diff)]   # TR
    ordered[3] = pts[np.argmax(diff)]   # BL
    return ordered


def detect_rectangular_surface(
    frame_bgr: np.ndarray,
    min_area_ratio: float = 0.08,
    max_area_ratio: float = 0.92,
) -> list[tuple[float, float]] | None:
    """Detect the largest prominent convex quadrilateral in normalized [0..1] coords."""
    h, w = frame_bgr.shape[:2]
    frame_area = float(h * w)
    gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(blur, 50, 150)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
    closed = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel)

    contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    best_quad: np.ndarray | None = None
    best_area = 0.0

    for cnt in contours:
        area = cv2.contourArea(cnt)
        if area < frame_area * min_area_ratio or area > frame_area * max_area_ratio:
            continue
        peri = cv2.arcLength(cnt, True)
        approx = cv2.approxPolyDP(cnt, 0.025 * peri, True)
        if len(approx) == 4 and cv2.isContourConvex(approx):
            if area > best_area:
                best_area = area
                best_quad = approx.reshape(4, 2)

    if best_quad is None:
        return None
    ordered = order_corners_clockwise(best_quad)
    return [(float(p[0] / w), float(p[1] / h)) for p in ordered]
