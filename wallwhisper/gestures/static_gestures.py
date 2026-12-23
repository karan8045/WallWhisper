"""Built-in static hand pose classifiers using normalized landmark features."""

from __future__ import annotations

from wallwhisper.vision.hand_tracker import TrackedHand


def classify_static_gesture(hand: TrackedHand) -> tuple[str, float]:
    """Classify standard static hand poses with confidence score."""
    f = hand.features
    thumb, idx, mid, ring, pinky = f.finger_extended

    # Pinch takes priority when thumb & index meet
    if f.pinch_ratio < 0.30:
        return ("pinch", max(0.65, min(0.98, 1.0 - f.pinch_ratio)))

    count = sum((idx, mid, ring, pinky))
    if count == 4 and thumb:
        return ("open_palm", 0.90)
    if count == 0 and not thumb:
        return ("closed_fist", 0.88)
    if count == 0 and thumb:
        # Check thumb direction using tip vs wrist y
        ty = hand.filtered_landmarks[4][1]
        wy = hand.filtered_landmarks[0][1]
        if ty < wy - f.scale * 0.35:
            return ("thumb_up", 0.86)
        if ty > wy + f.scale * 0.35:
            return ("thumb_down", 0.86)
    if idx and not mid and not ring and not pinky:
        return ("index_pointing", 0.88)
    if idx and mid and not ring and not pinky:
        return ("two_fingers", 0.86)
    if idx and mid and ring and not pinky:
        return ("three_fingers", 0.85)
    return ("unknown", 0.0)
