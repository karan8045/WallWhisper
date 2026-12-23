"""Frame preprocessing ensuring consistent mirroring across display and tracking."""

from __future__ import annotations

import cv2
import numpy as np


class FramePreprocessor:
    """Applies horizontal mirroring and optional scaling once per frame."""

    def __init__(self, mirror: bool = True, max_width: int | None = None) -> None:
        self.mirror = mirror
        self.max_width = max_width

    def process(self, frame_bgr: np.ndarray) -> np.ndarray:
        out = frame_bgr
        if self.mirror:
            out = cv2.flip(out, 1)
        if self.max_width and out.shape[1] > self.max_width:
            scale = self.max_width / float(out.shape[1])
            new_h = max(1, int(round(out.shape[0] * scale)))
            out = cv2.resize(out, (self.max_width, new_h), interpolation=cv2.INTER_AREA)
        return out

    @staticmethod
    def to_rgb(frame_bgr: np.ndarray) -> np.ndarray:
        return cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
