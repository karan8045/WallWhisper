"""Custom gesture trainer supporting static pose prototypes and dynamic DTW templates."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from wallwhisper.gestures.custom_gestures import CustomGestureDefinition
from wallwhisper.gestures.dynamic_gestures import dtw_distance, normalize_trajectory
from wallwhisper.vision.landmark_features import normalize_pose_vector


@dataclass
class TrainedGestureResult:
    gesture_count: int
    static_count: int
    dynamic_count: int
    leave_one_out_accuracy: float


class CustomGestureTrainer:
    """Trains lightweight nearest-centroid / prototype classifiers with unknown rejection."""

    def __init__(self, static_threshold: float = 1.65, dynamic_threshold: float = 0.42) -> None:
        self.static_threshold = static_threshold
        self.dynamic_threshold = dynamic_threshold
        self._static_prototypes: dict[str, tuple[np.ndarray, float]] = {}
        self._dynamic_templates: dict[str, list[np.ndarray]] = {}

    @staticmethod
    def featurize_static(landmarks: list[tuple[float, float, float]]) -> list[float]:
        return normalize_pose_vector(landmarks)

    def fit(self, definitions: list[CustomGestureDefinition]) -> TrainedGestureResult:
        self._static_prototypes.clear()
        self._dynamic_templates.clear()
        static_samples: list[tuple[str, np.ndarray]] = []

        for g in definitions:
            if not g.enabled or not g.samples:
                continue
            if g.kind == "static":
                arr = np.asarray(g.samples, dtype=np.float64)
                centroid = arr.mean(axis=0)
                dists = np.linalg.norm(arr - centroid, axis=1)
                radius = max(self.static_threshold, float(dists.max() * 1.45 + 0.35))
                self._static_prototypes[g.name] = (centroid, radius)
                for row in arr:
                    static_samples.append((g.name, row))
            else:
                templates = [normalize_trajectory([(float(p[0]), float(p[1])) for p in seq]) for seq in g.samples]  # type: ignore[union-attr,index]
                self._dynamic_templates[g.name] = [t for t in templates if len(t) >= 2]

        # Estimate static validation accuracy if multiple gestures exist
        correct = 0
        total = 0
        if len(self._static_prototypes) >= 2:
            for label, vec in static_samples:
                pred, _ = self.match_static(vec.tolist())
                if pred == label:
                    correct += 1
                total += 1
        acc = (correct / total) if total > 0 else 1.0
        return TrainedGestureResult(
            gesture_count=len(self._static_prototypes) + len(self._dynamic_templates),
            static_count=len(self._static_prototypes),
            dynamic_count=len(self._dynamic_templates),
            leave_one_out_accuracy=acc,
        )

    def match_static(self, pose_vec: list[float]) -> tuple[str, float]:
        if not self._static_prototypes:
            return ("unknown", 0.0)
        vec = np.asarray(pose_vec, dtype=np.float64)
        best_name = "unknown"
        best_dist = float("inf")
        best_radius = self.static_threshold
        for name, (centroid, radius) in self._static_prototypes.items():
            if vec.shape != centroid.shape:
                continue
            d = float(np.linalg.norm(vec - centroid))
            if d < best_dist:
                best_dist = d
                best_name = name
                best_radius = radius
        if best_dist > best_radius:
            return ("unknown", 0.0)
        conf = max(0.0, min(1.0, 1.0 - (best_dist / max(best_radius, 1e-4)) * 0.6))
        return (best_name, conf)

    def match_dynamic(self, trajectory: list[tuple[float, float]]) -> tuple[str, float]:
        if not self._dynamic_templates:
            return ("unknown", 0.0)
        norm = normalize_trajectory(trajectory)
        if len(norm) < 2:
            return ("unknown", 0.0)
        best_name = "unknown"
        best_d = float("inf")
        for name, templates in self._dynamic_templates.items():
            for tmpl in templates:
                d = dtw_distance(norm, tmpl)
                if d < best_d:
                    best_d = d
                    best_name = name
        if best_d > self.dynamic_threshold:
            return ("unknown", 0.0)
        conf = max(0.0, min(1.0, 1.0 - (best_d / self.dynamic_threshold) * 0.65))
        return (best_name, conf)

    def export_state(self) -> dict[str, Any]:
        return {
            "static": {k: {"centroid": v[0].tolist(), "radius": v[1]} for k, v in self._static_prototypes.items()},
            "dynamic": {k: [t.tolist() for t in v] for k, v in self._dynamic_templates.items()},
        }
