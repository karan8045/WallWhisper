"""Platform detection and permission/capability inspection."""

from __future__ import annotations

import platform
import shutil
import sys
from dataclasses import dataclass


@dataclass(frozen=True)
class PlatformCapabilities:
    os_name: str
    os_version: str
    architecture: str
    python_version: str
    has_opencv: bool
    has_mediapipe: bool
    has_pynput: bool
    has_sounddevice: bool
    has_sklearn: bool
    has_aruco: bool
    has_native_media_keys: bool
    media_backend: str
    accessibility_note: str
    camera_permission_note: str
    mic_permission_note: str


def _can_import(module: str) -> bool:
    try:
        __import__(module)
        return True
    except Exception:
        return False


def detect_platform_capabilities() -> PlatformCapabilities:
    """Detect OS features and optional library availability safely."""
    os_name = sys.platform
    has_cv2 = _can_import("cv2")
    has_aruco = False
    if has_cv2:
        try:
            import cv2  # type: ignore[import-untyped]
            has_aruco = hasattr(cv2, "aruco")
        except Exception:
            has_aruco = False

    if os_name == "darwin":
        media_backend = "pynput / osascript"
        has_native_media = shutil.which("osascript") is not None
        acc_note = (
            "On macOS, grant Accessibility permission to WallWhisper (or your terminal/Python) "
            "in System Settings → Privacy & Security → Accessibility before enabling system-wide input."
        )
        cam_note = "Allow camera access in System Settings → Privacy & Security → Camera."
        mic_note = "Allow microphone access in System Settings → Privacy & Security → Microphone (optional)."
    elif os_name == "win32":
        media_backend = "pynput virtual media keys"
        has_native_media = _can_import("pynput")
        acc_note = "Windows allows desktop input automation for foreground user sessions."
        cam_note = "Allow desktop apps to access your camera in Windows Settings → Privacy & Security."
        mic_note = "Allow desktop apps to access your microphone (optional for audio tap detection)."
    else:
        media_backend = "playerctl / pynput"
        has_native_media = shutil.which("playerctl") is not None or _can_import("pynput")
        acc_note = "On Linux, X11 sessions support pynput directly. Wayland may restrict global input injection."
        cam_note = "Ensure your user belongs to the 'video' group and /dev/video* is accessible."
        mic_note = "Ensure PulseAudio/PipeWire or ALSA input is available (optional)."

    return PlatformCapabilities(
        os_name=os_name,
        os_version=platform.platform(),
        architecture=platform.machine(),
        python_version=platform.python_version(),
        has_opencv=has_cv2,
        has_mediapipe=_can_import("mediapipe"),
        has_pynput=_can_import("pynput"),
        has_sounddevice=_can_import("sounddevice"),
        has_sklearn=_can_import("sklearn"),
        has_aruco=has_aruco,
        has_native_media_keys=has_native_media,
        media_backend=media_backend,
        accessibility_note=acc_note,
        camera_permission_note=cam_note,
        mic_permission_note=mic_note,
    )
