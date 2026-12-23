"""Paper Mode — experimental OpenCV detector for hand-drawn control panels on paper."""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np


@dataclass(frozen=True)
class DetectedPaperControl:
    shape: str  # "rectangle", "circle", "slider_line"
    norm_x: float
    norm_y: float
    norm_w: float
    norm_h: float
    suggested_label: str
    suggested_action: str
    confidence: float


class PaperInterfaceDetector:
    """Detects rectangles, circles, and horizontal sliders on a warped paper plane."""

    def detect(self, frame_bgr: np.ndarray, warp_size: tuple[int, int] = (800, 600)) -> list[DetectedPaperControl]:
        w, h = warp_size
        resized = cv2.resize(frame_bgr, (w, h), interpolation=cv2.INTER_AREA)
        gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        thresh = cv2.adaptiveThreshold(
            blurred, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 15, 6
        )
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
        cleaned = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel)

        contours, _ = cv2.findContours(cleaned, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        controls: list[DetectedPaperControl] = []

        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area < 350 or area > (w * h * 0.45):
                continue
            x, y, bw, bh = cv2.boundingRect(cnt)
            nx, ny, nw, nh = x / w, y / h, bw / w, bh / h
            peri = cv2.arcLength(cnt, True)
            if peri <= 0:
                continue
            circularity = 4.0 * np.pi * area / (peri * peri)
            approx = cv2.approxPolyDP(cnt, 0.04 * peri, True)
            aspect = bw / max(1.0, float(bh))

            roi = thresh[y : y + bh, x : x + bw]
            has_inner_ink = float(np.mean(roi > 0)) > 0.14

            if aspect >= 3.2 and nh < 0.08:
                controls.append(
                    DetectedPaperControl(
                        shape="slider_line",
                        norm_x=nx,
                        norm_y=ny,
                        norm_w=nw,
                        norm_h=max(nh, 0.05),
                        suggested_label="Slider",
                        suggested_action="media.volume_set",
                        confidence=min(0.9, 0.55 + aspect * 0.05),
                    )
                )
            elif circularity > 0.72:
                controls.append(
                    DetectedPaperControl(
                        shape="circle",
                        norm_x=nx,
                        norm_y=ny,
                        norm_w=nw,
                        norm_h=nh,
                        suggested_label="Pause / Toggle" if has_inner_ink else "Button",
                        suggested_action="media.play_pause",
                        confidence=min(0.92, circularity),
                    )
                )
            elif len(approx) == 4:
                label = "Play" if has_inner_ink and aspect > 1.1 else "Key / Button"
                action = "media.play_pause" if label == "Play" else "app.noop"
                controls.append(
                    DetectedPaperControl(
                        shape="rectangle",
                        norm_x=nx,
                        norm_y=ny,
                        norm_w=nw,
                        norm_h=nh,
                        suggested_label=label,
                        suggested_action=action,
                        confidence=0.78 if has_inner_ink else 0.68,
                    )
                )

        # Sort reading order (top-to-bottom, left-to-right)
        controls.sort(key=lambda c: (round(c.norm_y, 1), c.norm_x))
        return controls
