"""Main WallWhisper engine orchestrating capture, vision, calibration, contact, gestures, and safety."""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable

import numpy as np

from wallwhisper.audio.audio_capture import AudioTapCapture
from wallwhisper.audio.instruments import InstrumentAudioBank
from wallwhisper.audio.playback import AudioEngine
from wallwhisper.automation.action_registry import ActionRegistry
from wallwhisper.automation.emergency_stop import EmergencyStopController
from wallwhisper.automation.keyboard_controller import KeyboardController
from wallwhisper.automation.media_controller import MediaController
from wallwhisper.automation.mouse_controller import MouseController
from wallwhisper.calibration.auto_recalibration import AutoRecalibrator
from wallwhisper.calibration.coordinate_mapper import CoordinateMapper
from wallwhisper.calibration.surface_calibration import SurfaceCalibrationManager
from wallwhisper.camera.capture import CameraCapture, SyntheticCameraGenerator
from wallwhisper.camera.frame_buffer import LatestFrameBuffer
from wallwhisper.camera.preprocessing import FramePreprocessor
from wallwhisper.contact.base_detector import ContactContext
from wallwhisper.contact.sensor_fusion import SensorFusionEngine
from wallwhisper.contact.state_machine import ContactState, ContactStateMachine
from wallwhisper.core.config import AppConfig, AppMode, InteractionMode
from wallwhisper.core.event_bus import EventBus, EventType, InteractionEvent
from wallwhisper.core.permissions import detect_platform_capabilities
from wallwhisper.core.state_manager import StateManager
from wallwhisper.diagnostics.accuracy import AccuracyEvaluator
from wallwhisper.diagnostics.performance import PerformanceMonitor
from wallwhisper.gestures.gesture_recognizer import GestureEvent, GestureRecognizer
from wallwhisper.interactions.custom_controls import CustomControlPanelEngine
from wallwhisper.interactions.drawing import DrawingDocument
from wallwhisper.interactions.instruments import VirtualInstrumentsEngine
from wallwhisper.interactions.keyboard import VirtualKeyboardEngine
from wallwhisper.interactions.music import MusicControllerEngine
from wallwhisper.interactions.presentation import PresentationController
from wallwhisper.interactions.trackpad import VirtualTrackpadEngine
from wallwhisper.storage.database import Database
from wallwhisper.storage.model_storage import ModelStorage
from wallwhisper.vision.hand_tracker import HandTracker, TrackedHand

logger = logging.getLogger(__name__)


@dataclass
class ProcessedFrame:
    frame_bgr: np.ndarray
    timestamp: float
    hands: list[TrackedHand] = field(default_factory=list)
    contact_states: dict[int, ContactState] = field(default_factory=dict)
    contact_scores: dict[int, float] = field(default_factory=dict)
    contact_confidences: dict[int, float] = field(default_factory=dict)
    surface_points: dict[int, tuple[float, float]] = field(default_factory=dict)
    dwell_progress: dict[int, float] = field(default_factory=dict)
    gestures: list[GestureEvent] = field(default_factory=list)
    synthetic: bool = False
    drift_warning: bool = False


FrameCallback = Callable[[ProcessedFrame], None]


class WallWhisperEngine:
    """Headless orchestrator owning all CV threads, state, safety gates, and subsystems."""

    def __init__(self, db: Database | None = None) -> None:
        self.db = db or Database()
        self.model_storage = ModelStorage(self.db)
        self.config: AppConfig = self.db.load_config()
        self.capabilities = detect_platform_capabilities()
        self.event_bus = EventBus()
        self.state = StateManager()
        self.perf = PerformanceMonitor()
        self.accuracy = AccuracyEvaluator()

        # Frame pipeline
        self.frame_buffer = LatestFrameBuffer()
        self.preprocessor = FramePreprocessor(mirror=self.config.camera.mirror)
        self.capture = CameraCapture(self.config.camera, self.frame_buffer)
        self._synthetic_gen = SyntheticCameraGenerator(self.config.camera.width, self.config.camera.height)

        # Vision & calibration
        self.hand_tracker = HandTracker(self.config.tracking)
        self.calibration = SurfaceCalibrationManager()
        self.mapper = CoordinateMapper()
        self.recalibrator = AutoRecalibrator()

        # Contact & gestures
        self.fusion = SensorFusionEngine(self.config.contact)
        self.contact_sm = ContactStateMachine(self.config.contact)
        self.gestures = GestureRecognizer()

        # Audio & automation (disabled by default for safety!)
        self.audio = AudioEngine()
        self.audio_tap = AudioTapCapture(threshold_db=self.config.contact.audio_threshold_db)
        self.instrument_bank = InstrumentAudioBank(self.audio)
        self.mouse = MouseController()
        self.keyboard = KeyboardController()
        self.media = MediaController()
        self.actions = ActionRegistry()
        self._register_builtin_actions()

        # Interaction engines
        self.trackpad = VirtualTrackpadEngine(self.mouse, self.mapper)
        self.vkeyboard = VirtualKeyboardEngine(self.keyboard)
        self.drawing = DrawingDocument()
        self.music = MusicControllerEngine(self.media, self.audio)
        self.instruments = VirtualInstrumentsEngine(self.instrument_bank)
        self.control_panel = CustomControlPanelEngine(self.actions)
        self.presentation = PresentationController(self.keyboard)

        # Safety
        self.emergency = EmergencyStopController(self._on_emergency_stop)

        # Worker loop
        self._stop_event = threading.Event()
        self._worker_thread: threading.Thread | None = None
        self._frame_callbacks: list[FrameCallback] = []
        self._cb_lock = threading.Lock()
        self._drift_check_counter = 0

        self._load_saved_profiles()
        self.state.update(
            interaction_mode=self.config.contact.interaction_mode,
            system_control_enabled=False,
        )

    def _register_builtin_actions(self) -> None:
        self.actions.register("media.play_pause", "Media Play / Pause", "Media", lambda _a: (self.music.execute("play_pause"), True)[1])
        self.actions.register("media.next", "Media Next Track", "Media", lambda _a: (self.music.execute("next_track"), True)[1])
        self.actions.register("media.prev", "Media Previous Track", "Media", lambda _a: (self.music.execute("prev_track"), True)[1])
        self.actions.register("media.mute", "Mute Audio", "Media", lambda _a: (self.music.execute("mute"), True)[1])
        self.actions.register(
            "media.volume_set",
            "Set Volume",
            "Media",
            lambda a: (setattr(self.music, "volume", float(a.get("value", 0.7))), setattr(self.audio, "master_gain", self.music.volume), True)[2],
        )
        self.actions.register("key.left", "Previous Slide / Left", "Presentation", lambda _a: (self.presentation.prev_slide(), True)[1])
        self.actions.register("key.right", "Next Slide / Right", "Presentation", lambda _a: (self.presentation.next_slide(), True)[1])
        self.actions.register("key.escape", "Escape / Exit", "Presentation", lambda _a: (self.presentation.exit(), True)[1])

    def _load_saved_profiles(self) -> None:
        for profile in self.db.list_surface_profiles():
            try:
                self.calibration.load_surface(profile)
            except Exception:
                logger.exception("Skipping invalid saved surface profile: %s", profile.get("id"))
        if self.config.active_profile_id:
            self.calibration.set_active(self.config.active_profile_id)
        active = self.calibration.get_active()
        if active is not None:
            self.state.update(
                active_surface_id=active.surface_id,
                active_surface_name=active.name,
                calibrated=True,
            )
            saved_model = self.model_storage.load_model(active.surface_id)
            if saved_model:
                self.fusion.classifier.load_json_params(saved_model["params"])

    def add_frame_callback(self, cb: FrameCallback) -> None:
        with self._cb_lock:
            self._frame_callbacks.append(cb)

    def start(self, synthetic: bool = False) -> None:
        self.config.diagnostic_synthetic_mode = synthetic
        self.state.update(synthetic_mode=synthetic, paused=False)
        self.hand_tracker.initialize()
        self.audio.start()
        if self.config.contact.enable_audio_detector and self.config.safety.microphone_permission_granted:
            ok = self.audio_tap.start()
            self.state.update(mic_active=ok)

        self._stop_event.clear()
        if not synthetic:
            self.capture.start()
            self.state.update(camera_active=True, camera_name=f"Camera {self.config.camera.device_index}")
        else:
            self.state.update(camera_active=True, camera_name="Diagnostic Synthetic Feed")

        self.emergency.start_global_hotkey()
        if self._worker_thread is None or not self._worker_thread.is_alive():
            self._worker_thread = threading.Thread(target=self._vision_loop, name="WallWhisper-Vision", daemon=True)
            self._worker_thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        self.emergency.stop_global_hotkey()
        self.set_system_control(False)
        self.release_all_inputs()
        if self._worker_thread and self._worker_thread.is_alive():
            self._worker_thread.join(timeout=2.0)
        self._worker_thread = None
        self.capture.stop()
        self.audio_tap.stop()
        self.instrument_bank.stop_metronome()
        self.audio.stop()
        self.hand_tracker.close()
        self.state.update(camera_active=False, mic_active=False)
        self.db.save_config(self.config)

    def switch_camera(self, device_index: int, width: int | None = None, height: int | None = None, synthetic: bool = False) -> None:
        self.capture.stop()
        self.frame_buffer.clear()
        self.config.camera.device_index = device_index
        if width:
            self.config.camera.width = width
        if height:
            self.config.camera.height = height
        self.config.diagnostic_synthetic_mode = synthetic
        if not synthetic:
            self.capture = CameraCapture(self.config.camera, self.frame_buffer)
            self.capture.start()
            self.state.update(synthetic_mode=False, camera_active=True, camera_name=f"Camera {device_index}")
        else:
            self.state.update(synthetic_mode=True, camera_active=True, camera_name="Diagnostic Synthetic Feed")

    def set_mirror(self, mirror: bool) -> None:
        self.config.camera.mirror = mirror
        self.preprocessor.mirror = mirror

    def set_interaction_mode(self, mode: InteractionMode) -> None:
        self.config.contact.interaction_mode = mode
        self.fusion.config.interaction_mode = mode
        self.contact_sm.config.interaction_mode = mode
        self.state.update(interaction_mode=mode)

    def set_app_mode(self, mode: AppMode) -> None:
        self.state.update(app_mode=mode)

    def set_paused(self, paused: bool, reason: str = "") -> None:
        if paused:
            self.release_all_inputs()
        self.state.update(paused=paused, emergency_reason=reason if paused else "")

    def set_system_control(self, enabled: bool) -> None:
        self.config.safety.system_control_enabled = enabled
        self.mouse.enabled = enabled
        self.keyboard.enabled = enabled
        self.media.enabled = enabled
        if not enabled:
            self.release_all_inputs()
        self.state.update(system_control_enabled=enabled)

    def set_microphone_enabled(self, enabled: bool) -> bool:
        self.config.safety.microphone_permission_granted = enabled
        self.config.contact.enable_audio_detector = enabled
        if enabled:
            ok = self.audio_tap.start()
            self.state.update(mic_active=ok)
            return ok
        self.audio_tap.stop()
        self.state.update(mic_active=False)
        return False

    def release_all_inputs(self) -> None:
        self.mouse.release_all()
        self.keyboard.release_all()
        for ev in self.contact_sm.cancel_all(time.monotonic()):
            self.event_bus.publish(ev)

    def _on_emergency_stop(self, reason: str) -> None:
        self.set_system_control(False)
        self.set_paused(True, reason=reason)
        self.event_bus.publish(
            InteractionEvent(EventType.EMERGENCY_STOP, method="emergency_stop", metadata={"reason": reason})
        )

    def _vision_loop(self) -> None:
        while not self._stop_event.is_set():
            target_dt = 1.0 / max(5, self.config.camera.inference_fps)
            t0 = time.monotonic()

            if self.config.diagnostic_synthetic_mode:
                frame_bgr = self._synthetic_gen.generate()
                ts = time.monotonic()
                synthetic = True
            else:
                cap_frame = self.frame_buffer.get_latest(wait_timeout=0.05, only_new=True)
                if cap_frame is None:
                    continue
                frame_bgr = self.preprocessor.process(cap_frame.frame)
                ts = cap_frame.timestamp
                synthetic = cap_frame.synthetic

            rgb = self.preprocessor.to_rgb(frame_bgr)
            hands = self.hand_tracker.process(rgb, ts) if not synthetic else []
            snap = self.state.snapshot()

            # Optional drift monitoring every ~25 frames
            drift_warning = snap.drift_warning
            active_surface = self.calibration.get_active()
            if active_surface is not None and not synthetic:
                self._drift_check_counter += 1
                if self._drift_check_counter >= 25:
                    self._drift_check_counter = 0
                    report = self.recalibrator.check(frame_bgr)
                    drift_warning = report.drifted and report.confidence >= 0.55
                    if drift_warning != snap.drift_warning:
                        self.state.update(drift_warning=drift_warning)

            contact_states: dict[int, ContactState] = {}
            contact_scores: dict[int, float] = {}
            contact_confs: dict[int, float] = {}
            surface_pts: dict[int, tuple[float, float]] = {}
            dwell_prog: dict[int, float] = {}
            gesture_events: list[GestureEvent] = []
            active_ids: set[int] = set()
            top_hand_conf = 0.0
            top_contact_conf = 0.0
            active_method = self.config.contact.interaction_mode.value
            primary_cursor: tuple[float, float] | None = None

            if not snap.paused and hands:
                audio_ts = self.audio_tap.get_recent_impulse(ts) if self.audio_tap.running else None
                for hand in hands:
                    active_ids.add(hand.hand_id)
                    top_hand_conf = max(top_hand_conf, hand.confidence)
                    cam_xy = hand.features.index_tip_xy

                    resolved = self.calibration.resolve_point(cam_xy, margin=0.05)
                    if resolved is not None:
                        surf, s_xy = resolved
                        surface_id = surf.surface_id
                        inside = True
                    elif active_surface is not None:
                        s_xy = active_surface.map_point(cam_xy)
                        surface_id = active_surface.surface_id
                        inside = (-0.05 <= s_xy[0] <= 1.05) and (-0.05 <= s_xy[1] <= 1.05)
                    else:
                        # Uncalibrated fallback: use raw normalized camera coords directly
                        s_xy = cam_xy
                        surface_id = "camera"
                        inside = True

                    surface_pts[hand.hand_id] = s_xy
                    if primary_cursor is None:
                        primary_cursor = s_xy

                    ctx = ContactContext(
                        hand=hand,
                        surface_xy=s_xy,
                        timestamp=ts,
                        frame_bgr=frame_bgr,
                        audio_impulse_ts=audio_ts,
                    )
                    fused = self.fusion.evaluate(ctx)
                    contact_scores[hand.hand_id] = fused.score
                    contact_confs[hand.hand_id] = fused.confidence
                    top_contact_conf = max(top_contact_conf, fused.confidence)
                    active_method = fused.method

                    tip_state = hand.tips.get(8)
                    vel = (tip_state.velocity[0], tip_state.velocity[1]) if tip_state else (0.0, 0.0)
                    events = self.contact_sm.update(
                        hand_id=hand.hand_id,
                        finger_id=8,
                        surface_id=surface_id,
                        norm_x=s_xy[0],
                        norm_y=s_xy[1],
                        contact_score=fused.score,
                        confidence=fused.confidence,
                        method=fused.method,
                        velocity=vel,
                        timestamp=ts,
                        inside_surface=inside,
                        tracking_lost_grace_s=self.config.tracking.tracking_loss_grace_s,
                        tracking_cancel_s=self.config.tracking.tracking_cancel_s,
                    )
                    contact_states[hand.hand_id] = self.contact_sm.get_state(hand.hand_id)
                    dwell_prog[hand.hand_id] = self.contact_sm.get_dwell_progress(hand.hand_id, ts)

                    for ev in events:
                        self.event_bus.publish(ev)
                        self._route_interaction_event(ev, snap.app_mode)

                    g_evs = self.gestures.process(hand, ts)
                    gesture_events.extend(g_evs)
                    for ge in g_evs:
                        self.event_bus.publish(
                            InteractionEvent(
                                EventType.GESTURE,
                                timestamp=ts,
                                hand_id=hand.hand_id,
                                surface_id=surface_id,
                                norm_x=s_xy[0],
                                norm_y=s_xy[1],
                                confidence=ge.confidence,
                                method=ge.kind,
                                metadata={"gesture": ge.name},
                            )
                        )
                        custom_action = self.gestures.get_action_for(ge.name)
                        if custom_action and not snap.paused:
                            self.actions.execute(custom_action[0], custom_action[1])

            # Handle missing / lost hands safely
            for ev in self.contact_sm.handle_missing_hands(
                active_ids,
                ts,
                grace_s=self.config.tracking.tracking_loss_grace_s,
                cancel_s=self.config.tracking.tracking_cancel_s,
            ):
                self.event_bus.publish(ev)
                self._route_interaction_event(ev, snap.app_mode)

            self.state.update(hands_detected=len(hands))
            proc_ms = (time.monotonic() - t0) * 1000.0
            self.perf.record_inference(proc_ms, top_hand_conf, top_contact_conf, active_method, primary_cursor)

            pf = ProcessedFrame(
                frame_bgr=frame_bgr,
                timestamp=ts,
                hands=hands,
                contact_states=contact_states,
                contact_scores=contact_scores,
                contact_confidences=contact_confs,
                surface_points=surface_pts,
                dwell_progress=dwell_prog,
                gestures=gesture_events,
                synthetic=synthetic,
                drift_warning=drift_warning,
            )
            with self._cb_lock:
                callbacks = list(self._frame_callbacks)
            for cb in callbacks:
                try:
                    cb(pf)
                except Exception:
                    logger.exception("Frame callback error.")

            elapsed = time.monotonic() - t0
            if elapsed < target_dt:
                self._stop_event.wait(target_dt - elapsed)

    def _route_interaction_event(self, ev: InteractionEvent, mode: AppMode) -> None:
        if mode == AppMode.TRACKPAD:
            self.trackpad.handle_event(ev)
        elif mode == AppMode.KEYBOARD:
            if ev.event_type == EventType.POINTER_MOVE:
                self.vkeyboard.update_hover(ev.norm_x, ev.norm_y)
            elif ev.event_type == EventType.TAP:
                self.vkeyboard.press_at(ev.norm_x, ev.norm_y)
                self.instrument_bank.play_key_click()
        elif mode == AppMode.MUSIC:
            if ev.event_type == EventType.TAP:
                self.music.trigger_at(ev.norm_x, ev.norm_y)
        elif mode == AppMode.INSTRUMENTS:
            if ev.event_type == EventType.TOUCH_DOWN:
                self.instruments.trigger_down(ev.norm_x, ev.norm_y)
            elif ev.event_type in (EventType.DRAG_MOVE, EventType.TOUCH_MOVE):
                self.instruments.trigger_move(ev.norm_x, ev.norm_y, True)
            elif ev.event_type == EventType.TOUCH_UP:
                self.instruments.trigger_up()
        elif mode == AppMode.CUSTOM_CONTROLS:
            if ev.event_type in (EventType.TAP, EventType.DRAG_MOVE):
                self.control_panel.interact(ev.norm_x, ev.norm_y)
