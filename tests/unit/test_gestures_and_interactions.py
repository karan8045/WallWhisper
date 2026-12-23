"""Unit tests for gestures, keyboard hit-testing, sliders, audio sync, and drawing export."""

from __future__ import annotations

from pathlib import Path

from tests.fixtures.synthetic_hands import make_hand_landmarks
from wallwhisper.audio.synthesis import synthesize_drum, synthesize_piano_note, write_wav_file
from wallwhisper.automation.action_registry import ActionRegistry
from wallwhisper.automation.keyboard_controller import KeyboardController
from wallwhisper.contact.audio_detector import AudioTapDetector
from wallwhisper.contact.base_detector import ContactContext
from wallwhisper.gestures.custom_gestures import CustomGestureDefinition
from wallwhisper.gestures.gesture_trainer import CustomGestureTrainer
from wallwhisper.gestures.static_gestures import classify_static_gesture
from wallwhisper.interactions.custom_controls import ControlComponent, CustomControlPanelEngine
from wallwhisper.interactions.drawing import BrushTool, DrawingDocument, Stroke
from wallwhisper.interactions.keyboard import VirtualKeyboardEngine
from wallwhisper.vision.fingertip_tracker import FingertipTracker
from wallwhisper.vision.hand_tracker import TrackedHand
from wallwhisper.vision.landmark_features import extract_hand_features, normalize_pose_vector


def _tracked(lms: list[tuple[float, float, float]]) -> TrackedHand:
    tips = FingertipTracker().update(1, lms, 1.0)
    return TrackedHand(1, "Right", 0.95, lms, lms, extract_hand_features(lms), tips, 1.0)


def test_static_gesture_classification() -> None:
    palm = _tracked(make_hand_landmarks(index_extended=True, middle_extended=True, ring_extended=True, pinky_extended=True, thumb_extended=True))
    assert classify_static_gesture(palm)[0] == "open_palm"

    fist = _tracked(make_hand_landmarks(index_extended=False, middle_extended=False, ring_extended=False, pinky_extended=False, thumb_extended=False))
    assert classify_static_gesture(fist)[0] == "closed_fist"

    pinch = _tracked(make_hand_landmarks(pinch=True))
    assert classify_static_gesture(pinch)[0] == "pinch"


def test_custom_gesture_trainer_and_unknown_rejection() -> None:
    palm_vec = normalize_pose_vector(make_hand_landmarks())
    fist_vec = normalize_pose_vector(make_hand_landmarks(index_extended=False, middle_extended=False, ring_extended=False, pinky_extended=False, thumb_extended=False))
    trainer = CustomGestureTrainer(static_threshold=1.2)
    trainer.fit([
        CustomGestureDefinition(name="WavePose", kind="static", samples=[palm_vec, palm_vec]),
        CustomGestureDefinition(name="StopPose", kind="static", samples=[fist_vec, fist_vec]),
    ])
    assert trainer.match_static(palm_vec)[0] == "WavePose"
    assert trainer.match_static([9.0] * len(palm_vec))[0] == "unknown"


def test_keyboard_hit_testing_and_internal_buffer() -> None:
    kb = KeyboardController()
    kb.enabled = False  # safe mode
    eng = VirtualKeyboardEngine(kb, "numpad")
    k = eng.hit_test(0.10, 0.12)
    assert k is not None and k.label == "7"
    eng.press_key(k)
    assert eng.text_buffer == "7"


def test_slider_value_calculation_and_allowlist() -> None:
    reg = ActionRegistry()
    panel = CustomControlPanelEngine(reg)
    panel.components = [ControlComponent(kind="slider", label="Vol", x=0.1, y=0.2, w=0.8, h=0.2, action_id="app.noop")]
    comp = panel.interact(0.5, 0.3)
    assert comp is not None
    assert abs(comp.value - 0.5) < 1e-3
    # Unknown action blocked safely
    assert not reg.execute("os.exec_arbitrary_shell", {})


def test_audio_video_timestamp_sync() -> None:
    det = AudioTapDetector(sync_window_s=0.15)
    hand = _tracked(make_hand_landmarks())
    ev_sync = det.estimate(ContactContext(hand, (0.5, 0.5), timestamp=1.05, audio_impulse_ts=1.00))
    assert ev_sync.available and ev_sync.score > 0.5
    ev_late = det.estimate(ContactContext(hand, (0.5, 0.5), timestamp=1.50, audio_impulse_ts=1.00))
    assert ev_late.score == 0.0


def test_drawing_svg_and_audio_wav_export(tmp_path: Path) -> None:
    doc = DrawingDocument()
    doc.add_stroke(Stroke(BrushTool.PEN, "#6EE7F9", 3.0, 1.0, [(0.1, 0.1), (0.5, 0.5), (0.8, 0.2)]))
    svg_path = doc.export_svg(tmp_path / "test.svg")
    assert svg_path.exists() and "<path" in svg_path.read_text()

    wav_path = write_wav_file(tmp_path / "note.wav", synthesize_piano_note(60, 0.1))
    assert wav_path.exists() and wav_path.stat().st_size > 100
    assert len(synthesize_drum("kick")) > 1000
