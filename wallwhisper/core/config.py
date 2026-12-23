"""Typed application configuration and path helpers."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field, asdict
from enum import Enum
from pathlib import Path
from typing import Any


class InteractionMode(str, Enum):
    PINCH = "pinch"
    MONOCULAR_CONTACT = "monocular_contact"
    HOVER_DWELL = "hover_dwell"
    AUDIO_ASSISTED = "audio_assisted"
    STEREO = "stereo"
    DEPTH_SENSOR = "depth_sensor"


class AppMode(str, Enum):
    HOME = "home"
    LIVE_VISION = "live_vision"
    CALIBRATION = "calibration"
    TRACKPAD = "trackpad"
    KEYBOARD = "keyboard"
    DRAWING = "drawing"
    MUSIC = "music"
    INSTRUMENTS = "instruments"
    GESTURES = "gestures"
    CUSTOM_CONTROLS = "custom_controls"
    PROFILES = "profiles"
    DIAGNOSTICS = "diagnostics"
    SETTINGS = "settings"


class SurfaceType(str, Enum):
    TABLE = "table"
    WALL = "wall"
    NOTEBOOK = "notebook"
    FLOOR = "floor"
    CUSTOM = "custom"


class SmoothingMethod(str, Enum):
    ONE_EURO = "one_euro"
    EMA = "ema"
    KALMAN = "kalman"


def get_project_root() -> Path:
    """Return the root directory of the repository/bundle."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return Path(__file__).resolve().parents[2]


def get_data_dir() -> Path:
    """Return OS-appropriate user data directory for local SQLite and profiles."""
    override = os.environ.get("WALLWHISPER_DATA_DIR")
    if override:
        path = Path(override).expanduser()
    elif sys.platform == "darwin":
        path = Path.home() / "Library" / "Application Support" / "WallWhisper"
    elif sys.platform == "win32":
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        path = Path(base) / "WallWhisper"
    else:
        base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
        path = Path(base) / "wallwhisper"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_model_path(filename: str = "hand_landmarker.task") -> Path:
    """Locate the MediaPipe hand landmarker model file."""
    candidates = [
        get_project_root() / "assets" / "models" / filename,
        get_data_dir() / "models" / filename,
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]


@dataclass
class CameraConfig:
    device_index: int = 0
    width: int = 1280
    height: int = 720
    target_fps: int = 30
    inference_fps: int = 30
    mirror: bool = True
    auto_reconnect: bool = True
    backend: str = "auto"


@dataclass
class TrackingConfig:
    max_hands: int = 2
    min_detection_confidence: float = 0.55
    min_presence_confidence: float = 0.5
    min_tracking_confidence: float = 0.5
    smoothing: SmoothingMethod = SmoothingMethod.ONE_EURO
    one_euro_min_cutoff: float = 1.4
    one_euro_beta: float = 0.08
    one_euro_d_cutoff: float = 1.0
    ema_alpha: float = 0.35
    kalman_process_noise: float = 1e-2
    kalman_measurement_noise: float = 5e-2
    tracking_loss_grace_s: float = 0.35
    tracking_cancel_s: float = 1.0


@dataclass
class ContactConfig:
    interaction_mode: InteractionMode = InteractionMode.PINCH
    enable_motion_detector: bool = True
    enable_depth_estimator: bool = True
    enable_posture_detector: bool = True
    enable_shadow_detector: bool = False
    enable_audio_detector: bool = False
    enable_classifier: bool = True
    press_threshold: float = 0.62
    release_threshold: float = 0.42
    pinch_press_ratio: float = 0.32
    pinch_release_ratio: float = 0.45
    dwell_duration_s: float = 0.75
    dwell_radius_norm: float = 0.035
    debounce_s: float = 0.12
    double_tap_window_s: float = 0.38
    long_press_s: float = 0.55
    drag_distance_norm: float = 0.025
    cooldown_s: float = 0.08
    audio_threshold_db: float = 12.0
    audio_sync_window_s: float = 0.14
    weight_motion: float = 0.30
    weight_depth: float = 0.25
    weight_posture: float = 0.20
    weight_shadow: float = 0.10
    weight_audio: float = 0.25
    weight_classifier: float = 0.40


@dataclass
class SafetyConfig:
    system_control_enabled: bool = False
    emergency_hotkey: str = "ctrl+shift+space"
    microphone_permission_granted: bool = False
    camera_permission_granted: bool = False
    record_camera_allowed: bool = False


@dataclass
class OverlayConfig:
    show_skeleton: bool = True
    show_fingertips: bool = True
    show_palm_orientation: bool = False
    show_confidence: bool = True
    show_surface_bounds: bool = True
    show_trails: bool = True
    show_motion_vectors: bool = False
    show_zones: bool = True
    show_status_badge: bool = True
    presentation_mode: bool = False


@dataclass
class AppConfig:
    camera: CameraConfig = field(default_factory=CameraConfig)
    tracking: TrackingConfig = field(default_factory=TrackingConfig)
    contact: ContactConfig = field(default_factory=ContactConfig)
    safety: SafetyConfig = field(default_factory=SafetyConfig)
    overlays: OverlayConfig = field(default_factory=OverlayConfig)
    onboarding_completed: bool = False
    diagnostic_synthetic_mode: bool = False
    active_profile_id: str | None = None
    active_surface_type: SurfaceType = SurfaceType.TABLE

    def to_dict(self) -> dict[str, Any]:
        """Serialize configuration to a JSON-compatible dictionary."""
        raw = asdict(self)
        raw["tracking"]["smoothing"] = self.tracking.smoothing.value
        raw["contact"]["interaction_mode"] = self.contact.interaction_mode.value
        raw["active_surface_type"] = self.active_surface_type.value
        return raw

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AppConfig":
        """Construct configuration safely from a dictionary."""
        cfg = cls()
        if "camera" in data and isinstance(data["camera"], dict):
            for k, v in data["camera"].items():
                if hasattr(cfg.camera, k):
                    setattr(cfg.camera, k, v)
        if "tracking" in data and isinstance(data["tracking"], dict):
            for k, v in data["tracking"].items():
                if k == "smoothing":
                    try:
                        cfg.tracking.smoothing = SmoothingMethod(v)
                    except ValueError:
                        pass
                elif hasattr(cfg.tracking, k):
                    setattr(cfg.tracking, k, v)
        if "contact" in data and isinstance(data["contact"], dict):
            for k, v in data["contact"].items():
                if k == "interaction_mode":
                    try:
                        cfg.contact.interaction_mode = InteractionMode(v)
                    except ValueError:
                        pass
                elif hasattr(cfg.contact, k):
                    setattr(cfg.contact, k, v)
        if "safety" in data and isinstance(data["safety"], dict):
            for k, v in data["safety"].items():
                if hasattr(cfg.safety, k):
                    # Always boot in safe app-only test mode
                    if k == "system_control_enabled":
                        continue
                    setattr(cfg.safety, k, v)
        if "overlays" in data and isinstance(data["overlays"], dict):
            for k, v in data["overlays"].items():
                if hasattr(cfg.overlays, k):
                    setattr(cfg.overlays, k, v)
        cfg.onboarding_completed = bool(data.get("onboarding_completed", False))
        cfg.active_profile_id = data.get("active_profile_id")
        try:
            cfg.active_surface_type = SurfaceType(
                data.get("active_surface_type", SurfaceType.TABLE.value)
            )
        except ValueError:
            cfg.active_surface_type = SurfaceType.TABLE
        return cfg
