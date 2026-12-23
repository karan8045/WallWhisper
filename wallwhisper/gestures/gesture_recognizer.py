"""Unified gesture recognizer combining built-in, custom static, and dynamic gestures."""

from __future__ import annotations

from dataclasses import dataclass

from wallwhisper.gestures.custom_gestures import CustomGestureDefinition
from wallwhisper.gestures.dynamic_gestures import DynamicGestureDetector
from wallwhisper.gestures.gesture_trainer import CustomGestureTrainer, TrainedGestureResult
from wallwhisper.gestures.static_gestures import classify_static_gesture
from wallwhisper.vision.hand_tracker import TrackedHand
from wallwhisper.vision.landmark_features import normalize_pose_vector


@dataclass(frozen=True)
class GestureEvent:
    name: str
    kind: str  # "static" | "dynamic" | "custom"
    confidence: float
    hand_id: int
    timestamp: float


class GestureRecognizer:
    """Runs static, dynamic, and user-trained gesture recognition with cooldown & unknown rejection."""

    def __init__(self) -> None:
        self.dynamic = DynamicGestureDetector()
        self.trainer = CustomGestureTrainer()
        self._definitions: dict[str, CustomGestureDefinition] = {}
        self._last_static: dict[int, str] = {}

    def train_custom(self, definitions: list[CustomGestureDefinition]) -> TrainedGestureResult:
        self._definitions = {d.name: d for d in definitions}
        return self.trainer.fit(definitions)

    def get_action_for(self, gesture_name: str) -> tuple[str, dict[str, object]] | None:
        d = self._definitions.get(gesture_name)
        if d is None or not d.enabled:
            return None
        return (d.action_id, dict(d.action_args))

    def process(self, hand: TrackedHand, timestamp: float) -> list[GestureEvent]:
        events: list[GestureEvent] = []

        # 1) Custom static pose takes priority over built-in if confidently matched
        pose_vec = normalize_pose_vector(hand.filtered_landmarks)
        c_name, c_conf = self.trainer.match_static(pose_vec)
        if c_name != "unknown" and c_conf >= 0.55:
            if self._last_static.get(hand.hand_id) != c_name:
                self._last_static[hand.hand_id] = c_name
                events.append(GestureEvent(c_name, "custom", c_conf, hand.hand_id, timestamp))
        else:
            s_name, s_conf = classify_static_gesture(hand)
            if s_name != "unknown" and self._last_static.get(hand.hand_id) != s_name:
                self._last_static[hand.hand_id] = s_name
                events.append(GestureEvent(s_name, "static", s_conf, hand.hand_id, timestamp))
            elif s_name == "unknown":
                self._last_static.pop(hand.hand_id, None)

        # 2) Dynamic gesture recognition from index tip motion
        tip = hand.tips.get(8)
        if tip is not None:
            dyn = self.dynamic.update(hand.hand_id, (tip.position[0], tip.position[1]), timestamp)
            if dyn is not None:
                events.append(GestureEvent(dyn[0], "dynamic", dyn[1], hand.hand_id, timestamp))
        return events

    def reset(self) -> None:
        self.dynamic.reset()
        self._last_static.clear()
