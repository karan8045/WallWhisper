"""MediaPipe Hand Landmarker wrapper with raw/filtered streams and persistent IDs."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from wallwhisper.core.config import TrackingConfig, get_model_path
from wallwhisper.vision.fingertip_tracker import FingertipTracker, TipState
from wallwhisper.vision.hand_identity import HandIdentityTracker
from wallwhisper.vision.landmark_features import HandFeatures, extract_hand_features
from wallwhisper.vision.smoothing import LandmarkSmoother

logger = logging.getLogger(__name__)


@dataclass
class TrackedHand:
    hand_id: int
    handedness: str
    confidence: float
    raw_landmarks: list[tuple[float, float, float]]
    filtered_landmarks: list[tuple[float, float, float]]
    features: HandFeatures
    tips: dict[int, TipState] = field(default_factory=dict)
    timestamp: float = 0.0


class HandTracker:
    """Real-time hand detector backed by MediaPipe Hand Landmarker (Tasks API)."""

    def __init__(self, config: TrackingConfig, model_path: Path | None = None) -> None:
        self.config = config
        self.model_path = model_path or get_model_path()
        self._landmarker: Any = None
        self._identity = HandIdentityTracker()
        self._tips = FingertipTracker()
        self._smoothers: dict[int, LandmarkSmoother] = {}
        self._last_ts_ms = -1
        self._available = False
        self._init_error = ""

    @property
    def available(self) -> bool:
        return self._available

    @property
    def init_error(self) -> str:
        return self._init_error

    def initialize(self) -> bool:
        if self._available and self._landmarker is not None:
            return True
        if not self.model_path.exists():
            self._init_error = f"Hand landmarker model not found at {self.model_path}"
            logger.warning(self._init_error)
            return False
        try:
            import mediapipe as mp  # type: ignore[import-untyped]
            from mediapipe.tasks import python as mp_python  # type: ignore[import-untyped]
            from mediapipe.tasks.python import vision  # type: ignore[import-untyped]

            base_options = mp_python.BaseOptions(model_asset_path=str(self.model_path))
            options = vision.HandLandmarkerOptions(
                base_options=base_options,
                running_mode=vision.RunningMode.VIDEO,
                num_hands=self.config.max_hands,
                min_hand_detection_confidence=self.config.min_detection_confidence,
                min_hand_presence_confidence=self.config.min_presence_confidence,
                min_tracking_confidence=self.config.min_tracking_confidence,
            )
            self._mp = mp
            self._landmarker = vision.HandLandmarker.create_from_options(options)
            self._available = True
            self._init_error = ""
            logger.info("MediaPipe Hand Landmarker initialized from %s", self.model_path)
            return True
        except Exception as exc:
            self._available = False
            self._init_error = str(exc)
            logger.exception("Failed to initialize MediaPipe Hand Landmarker.")
            return False

    def close(self) -> None:
        if self._landmarker is not None:
            try:
                self._landmarker.close()
            except Exception:
                pass
            self._landmarker = None
        self._available = False

    def _make_smoother(self) -> LandmarkSmoother:
        return LandmarkSmoother(
            method=self.config.smoothing,
            min_cutoff=self.config.one_euro_min_cutoff,
            beta=self.config.one_euro_beta,
            d_cutoff=self.config.one_euro_d_cutoff,
            ema_alpha=self.config.ema_alpha,
            kalman_process_noise=self.config.kalman_process_noise,
            kalman_measurement_noise=self.config.kalman_measurement_noise,
        )

    def reset_smoothing(self) -> None:
        self._smoothers.clear()
        self._tips.clear()

    def process(self, frame_rgb: np.ndarray, timestamp: float) -> list[TrackedHand]:
        """Run detection on an RGB frame and return tracked hands with raw & filtered streams."""
        if not self._available or self._landmarker is None:
            return []

        ts_ms = int(timestamp * 1000.0)
        if ts_ms <= self._last_ts_ms:
            ts_ms = self._last_ts_ms + 1
        self._last_ts_ms = ts_ms

        mp_image = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=frame_rgb)
        result = self._landmarker.detect_for_video(mp_image, ts_ms)

        if not result.hand_landmarks:
            self._tips.prune_missing(set())
            return []

        raw_list: list[list[tuple[float, float, float]]] = []
        id_inputs: list[tuple[tuple[float, float], str]] = []
        scores: list[float] = []

        for idx, lm_list in enumerate(result.hand_landmarks):
            pts = [(float(lm.x), float(lm.y), float(lm.z)) for lm in lm_list]
            raw_list.append(pts)
            handedness = "Unknown"
            score = 0.0
            if result.handedness and idx < len(result.handedness) and result.handedness[idx]:
                cat = result.handedness[idx][0]
                handedness = str(getattr(cat, "category_name", "Unknown"))
                score = float(getattr(cat, "score", 0.0))
            id_inputs.append(((pts[0][0], pts[0][1]), handedness))
            scores.append(score)

        hand_ids = self._identity.assign(id_inputs, timestamp)
        active_ids = set(hand_ids)

        # Remove smoothers for disappeared hands
        for hid in list(self._smoothers.keys()):
            if hid not in active_ids:
                del self._smoothers[hid]
        self._tips.prune_missing(active_ids)

        tracked: list[TrackedHand] = []
        for hid, raw_pts, (_, handedness), score in zip(hand_ids, raw_list, id_inputs, scores):
            if hid not in self._smoothers:
                self._smoothers[hid] = self._make_smoother()
            filtered = self._smoothers[hid].filter(raw_pts, timestamp)
            features = extract_hand_features(filtered)
            tips = self._tips.update(hid, filtered, timestamp)
            tracked.append(
                TrackedHand(
                    hand_id=hid,
                    handedness=handedness,
                    confidence=score,
                    raw_landmarks=raw_pts,
                    filtered_landmarks=filtered,
                    features=features,
                    tips=tips,
                    timestamp=timestamp,
                )
            )
        return tracked

    def get_trail(self, hand_id: int, finger_id: int = 8) -> list[tuple[float, float]]:
        return self._tips.get_trail(hand_id, finger_id)
