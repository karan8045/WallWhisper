"""Camera device enumeration and supported resolution probing."""

from __future__ import annotations

import logging
import sys
from dataclasses import dataclass

import cv2

logger = logging.getLogger(__name__)

STANDARD_RESOLUTIONS: list[tuple[int, int]] = [
    (640, 480),
    (1280, 720),
    (1920, 1080),
]


@dataclass(frozen=True)
class CameraDevice:
    index: int
    name: str
    supported_resolutions: tuple[tuple[int, int], ...]
    default_width: int
    default_height: int
    fps: float


def enumerate_cameras(max_index: int = 5) -> list[CameraDevice]:
    """Probe available local cameras safely and return basic capabilities."""
    devices: list[CameraDevice] = []
    backend = cv2.CAP_AVFOUNDATION if sys.platform == "darwin" and hasattr(cv2, "CAP_AVFOUNDATION") else cv2.CAP_ANY
    for idx in range(max_index):
        cap = cv2.VideoCapture(idx, backend)
        if not cap.isOpened():
            cap.release()
            continue
        try:
            default_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 640)
            default_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 480)
            fps = float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
            supported: list[tuple[int, int]] = []
            for w, h in STANDARD_RESOLUTIONS:
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, w)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)
                got_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
                got_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
                if (got_w, got_h) == (w, h):
                    supported.append((w, h))
            if not supported:
                supported.append((default_w, default_h))
            label = f"Camera {idx}"
            if idx == 0 and sys.platform == "darwin":
                label = "Built-in / Default Camera (0)"
            elif idx > 0:
                label = f"External / Continuity Camera ({idx})"
            devices.append(
                CameraDevice(
                    index=idx,
                    name=label,
                    supported_resolutions=tuple(supported),
                    default_width=default_w,
                    default_height=default_h,
                    fps=fps if fps > 0 else 30.0,
                )
            )
        except Exception:
            logger.exception("Failed probing camera %d", idx)
        finally:
            cap.release()
    return devices
