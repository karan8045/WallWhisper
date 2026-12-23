"""Unit tests for contact state machine, hysteresis, double tap, drag, tracking loss, and ML classifier."""

from __future__ import annotations

import numpy as np

from wallwhisper.contact.contact_classifier import PersonalizedContactClassifier, TrainingSample
from wallwhisper.contact.state_machine import ContactState, ContactStateMachine
from wallwhisper.core.config import ContactConfig, InteractionMode
from wallwhisper.core.event_bus import EventType


def test_tap_and_double_tap_transitions() -> None:
    sm = ContactStateMachine(ContactConfig(interaction_mode=InteractionMode.MONOCULAR_CONTACT))
    events = []
    # First tap: hover -> candidate -> down -> up (tap)
    seq = [
        (0.00, 0.1), (0.05, 0.8), (0.12, 0.85), (0.18, 0.1),
        (0.28, 0.1), (0.31, 0.82), (0.36, 0.84), (0.42, 0.1),
    ]
    for ts, score in seq:
        events.extend(
            sm.update(
                hand_id=1, finger_id=8, surface_id="s1",
                norm_x=0.5, norm_y=0.5, contact_score=score, confidence=0.9,
                method="test", velocity=(0.0, 0.0), timestamp=ts,
            )
        )
    types = [e.event_type for e in events]
    assert EventType.TAP in types
    assert EventType.DOUBLE_TAP in types


def test_long_press_and_drag_cancellation_on_tracking_loss() -> None:
    sm = ContactStateMachine(ContactConfig(long_press_s=0.3, drag_distance_norm=0.04))
    events = []
    # Press and hold past long press
    for ts, x in [(0.0, 0.5), (0.05, 0.5), (0.12, 0.5), (0.50, 0.5), (0.55, 0.62)]:
        events.extend(
            sm.update(
                hand_id=2, finger_id=8, surface_id="s1",
                norm_x=x, norm_y=0.5, contact_score=0.9, confidence=0.9,
                method="test", velocity=(0.0, 0.0), timestamp=ts,
            )
        )
    types = [e.event_type for e in events]
    assert EventType.LONG_PRESS in types
    assert EventType.DRAG_START in types
    assert sm.get_state(2) == ContactState.DRAG

    # Missing hand beyond grace period cancels drag and releases touch
    loss_events = sm.handle_missing_hands(active_hand_ids=set(), timestamp=1.2, grace_s=0.3, cancel_s=2.0)
    loss_types = [e.event_type for e in loss_events]
    assert EventType.DRAG_END in loss_types
    assert EventType.TOUCH_UP in loss_types
    assert sm.get_state(2) == ContactState.TRACKING_LOST


def test_dwell_activation() -> None:
    cfg = ContactConfig(interaction_mode=InteractionMode.HOVER_DWELL, dwell_duration_s=0.5)
    sm = ContactStateMachine(cfg)
    events = []
    for ts in [0.0, 0.2, 0.4, 0.55]:
        events.extend(
            sm.update(
                hand_id=1, finger_id=8, surface_id="s1",
                norm_x=0.3, norm_y=0.3, contact_score=0.0, confidence=0.9,
                method="hover_dwell", velocity=(0.0, 0.0), timestamp=ts,
            )
        )
    assert any(e.event_type == EventType.TAP for e in events)


def test_personalized_contact_classifier_training_and_json_roundtrip() -> None:
    rng = np.random.default_rng(7)
    samples: list[TrainingSample] = []
    for s_idx in range(4):
        sid = f"session_{s_idx}"
        for _ in range(8):
            samples.append(TrainingSample(features=(rng.normal(2.0, 0.3, 4)).tolist(), label=1, session_id=sid))
            samples.append(TrainingSample(features=(rng.normal(-2.0, 0.3, 4)).tolist(), label=0, session_id=sid))
    clf = PersonalizedContactClassifier(model_type="logistic")
    metrics = clf.train(samples)
    assert metrics["split_mode"] == "session_grouped"
    assert metrics["val_f1"] >= 0.85

    params = clf.export_json_params()
    restored = PersonalizedContactClassifier()
    assert restored.load_json_params(params)
    assert restored.predict_proba([2.0, 2.0, 2.0, 2.0]) > 0.8
    assert restored.predict_proba([-2.0, -2.0, -2.0, -2.0]) < 0.2
