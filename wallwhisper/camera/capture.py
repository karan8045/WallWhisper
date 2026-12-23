"""Non-blocking background OpenCV camera capture with reconnection and clean shutdown."""

from __future__ import annotations

import logging
import sys
import threading
import time

import cv2
import numpy as np

from wallwhisper.camera.frame_buffer import LatestFrameBuffer
from wallwhisper.core.config import CameraConfig

logger = logging.getLogger(__name__)


def _select_backend(backend_name: str) -> int:
    name = backend_name.lower()
    if name == "avfoundation" and hasattr(cv2, "CAP_AVFOUNDATION"):
        return cv2.CAP_AVFOUNDATION
    if name == "dshow" and hasattr(cv2, "CAP_DSHOW"):
        return cv2.CAP_DSHOW
    if name == "v4l2" and hasattr(cv2, "CAP_V4L2"):
        return cv2.CAP_V4L2
    if sys.platform == "darwin" and hasattr(cv2, "CAP_AVFOUNDATION"):
        return cv2.CAP_AVFOUNDATION
    if sys.platform == "win32" and hasattr(cv2, "CAP_DSHOW"):
        return cv2.CAP_DSHOW
    return cv2.CAP_ANY


class CameraCapture:
    """Dedicated camera reader thread writing into a single-slot LatestFrameBuffer."""

    def __init__(self, config: CameraConfig, buffer: LatestFrameBuffer) -> None:
        self.config = config
        self.buffer = buffer
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._cap: cv2.VideoCapture | None = None
        self._lock = threading.Lock()
        self._connected = False
        self._actual_width = config.width
        self._actual_height = config.height
        self._actual_fps = 0.0
        self._last_error = ""
        self._frame_count = 0

    @property
    def connected(self) -> bool:
        with self._lock:
            return self._connected

    @property
    def last_error(self) -> str:
        with self._lock:
            return self._last_error

    @property
    def measured_fps(self) -> float:
        with self._lock:
            return self._actual_fps

    @property
    def resolution(self) -> tuple[int, int]:
        with self._lock:
            return self._actual_width, self._actual_height

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, name="WallWhisper-Camera", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 2.0) -> None:
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=timeout)
        self._release_capture()
        self._thread = None

    def _open_capture(self) -> bool:
        backend = _select_backend(self.config.backend)
        try:
            cap = cv2.VideoCapture(self.config.device_index, backend)
            if not cap.isOpened() and backend != cv2.CAP_ANY:
                cap.release()
                cap = cv2.VideoCapture(self.config.device_index)
            if not cap.isOpened():
                with self._lock:
                    self._connected = False
                    self._last_error = f"Unable to open camera index {self.config.device_index}."
                return False

            cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.config.width)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.config.height)
            cap.set(cv2.CAP_PROP_FPS, self.config.target_fps)
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

            actual_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or self.config.width)
            actual_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or self.config.height)
            with self._lock:
                self._cap = cap
                self._connected = True
                self._actual_width = actual_w
                self._actual_height = actual_h
                self._last_error = ""
            logger.info("Opened camera %d at %dx%d", self.config.device_index, actual_w, actual_h)
            return True
        except Exception as exc:
            with self._lock:
                self._connected = False
                self._last_error = str(exc)
            logger.exception("Error opening camera %d", self.config.device_index)
            return False

    def _release_capture(self) -> None:
        with self._lock:
            cap = self._cap
            self._cap = None
            self._connected = False
        if cap is not None:
            try:
                cap.release()
            except Exception:
                logger.exception("Error releasing camera handle.")

    def _run(self) -> None:
        fps_start = time.monotonic()
        fps_frames = 0
        consecutive_failures = 0

        while not self._stop_event.is_set():
            if not self.connected:
                if not self._open_capture():
                    if not self.config.auto_reconnect:
                        break
                    self._stop_event.wait(1.0)
                    continue

            cap = self._cap
            if cap is None:
                continue

            ok, frame = cap.read()
            ts = time.monotonic()
            if not ok or frame is None:
                consecutive_failures += 1
                if consecutive_failures >= 15:
                    logger.warning("Camera %d disconnected after %d failed reads.", self.config.device_index, consecutive_failures)
                    with self._lock:
                        self._last_error = "Camera stream interrupted. Attempting reconnect..."
                    self._release_capture()
                    consecutive_failures = 0
                    if not self.config.auto_reconnect:
                        break
                    self._stop_event.wait(0.5)
                else:
                    self._stop_event.wait(0.01)
                continue

            consecutive_failures = 0
            self.buffer.push(frame, timestamp=ts, synthetic=False)
            self._frame_count += 1
            fps_frames += 1
            elapsed = ts - fps_start
            if elapsed >= 0.5:
                with self._lock:
                    self._actual_fps = fps_frames / elapsed
                fps_start = ts
                fps_frames = 0

        self._release_capture()


class SyntheticCameraGenerator:
    """Explicitly labeled diagnostic frame generator when no live webcam is available."""

    def __init__(self, width: int = 1280, height: int = 720, fps: int = 30) -> None:
        self.width = width
        self.height = height
        self.fps = fps
        self._start = time.monotonic()

    def generate(self) -> np.ndarray:
        t = time.monotonic() - self._start
        img = np.full((self.height, self.width, 3), (16, 13, 10), dtype=np.uint8)
        # Subtle grid
        step = 60
        for x in range(0, self.width, step):
            cv2.line(img, (x, 0), (x, self.height), (28, 25, 22), 1)
        for y in range(0, self.height, step):
            cv2.line(img, (0, y), (self.width, y), (28, 25, 22), 1)
        # Mock desk rectangle for calibration demonstration
        margin_x = int(self.width * 0.22)
        margin_y = int(self.height * 0.24)
        pts = np.array(
            [
                [margin_x + 40, margin_y],
                [self.width - margin_x - 40, margin_y],
                [self.width - margin_x + 30, self.height - margin_y + 40],
                [margin_x - 30, self.height - margin_y + 40],
            ],
            dtype=np.int32,
        )
        cv2.polylines(img, [pts], True, (80, 90, 110), 2)
        pulse_x = int(self.width * (0.5 + 0.18 * np.sin(t * 0.8)))
        pulse_y = int(self.height * (0.5 + 0.12 * np.cos(t * 1.1)))
        cv2.circle(img, (pulse_x, pulse_y), 14, (249, 231, 110), 2)
        cv2.putText(
            img,
            "DIAGNOSTIC MODE — NO LIVE WEBCAM ACTIVE",
            (28, 42),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.75,
            (36, 191, 251),
            2,
            cv2.LINE_AA,
        )
        cv2.putText(
            img,
            "Synthetic test pattern only — select a real camera for live tracking",
            (28, 72),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.52,
            (180, 165, 148),
            1,
            cv2.LINE_AA,
        )
        return img
