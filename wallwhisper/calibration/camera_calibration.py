"""Optional checkerboard camera intrinsic calibration tool."""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np


@dataclass
class CameraIntrinsics:
    camera_matrix: np.ndarray
    dist_coeffs: np.ndarray
    reprojection_error: float
    image_size: tuple[int, int]

    def to_dict(self) -> dict[str, object]:
        return {
            "camera_matrix": self.camera_matrix.tolist(),
            "dist_coeffs": self.dist_coeffs.tolist(),
            "reprojection_error": float(self.reprojection_error),
            "image_size": list(self.image_size),
        }

    def undistort(self, frame: np.ndarray) -> np.ndarray:
        return cv2.undistort(frame, self.camera_matrix, self.dist_coeffs)


class CheckerboardCalibrator:
    """Collects checkerboard corner observations and computes camera intrinsics."""

    def __init__(self, pattern_size: tuple[int, int] = (9, 6), square_size: float = 1.0) -> None:
        self.pattern_size = pattern_size
        self.square_size = square_size
        self._objpoints: list[np.ndarray] = []
        self._imgpoints: list[np.ndarray] = []
        self._image_size: tuple[int, int] | None = None
        objp = np.zeros((pattern_size[0] * pattern_size[1], 3), np.float32)
        objp[:, :2] = np.mgrid[0 : pattern_size[0], 0 : pattern_size[1]].T.reshape(-1, 2) * square_size
        self._template_objp = objp

    @property
    def sample_count(self) -> int:
        return len(self._imgpoints)

    def add_frame(self, frame_bgr: np.ndarray) -> bool:
        gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
        found, corners = cv2.findChessboardCorners(gray, self.pattern_size, None)
        if not found:
            return False
        criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.001)
        refined = cv2.cornerSubPix(gray, corners, (11, 11), (-1, -1), criteria)
        self._objpoints.append(self._template_objp)
        self._imgpoints.append(refined)
        self._image_size = (gray.shape[1], gray.shape[0])
        return True

    def calibrate(self) -> CameraIntrinsics | None:
        if len(self._imgpoints) < 5 or self._image_size is None:
            return None
        rms, K, dist, _, _ = cv2.calibrateCamera(
            self._objpoints, self._imgpoints, self._image_size, None, None
        )
        return CameraIntrinsics(
            camera_matrix=K,
            dist_coeffs=dist,
            reprojection_error=float(rms),
            image_size=self._image_size,
        )

    def reset(self) -> None:
        self._objpoints.clear()
        self._imgpoints.clear()
        self._image_size = None
