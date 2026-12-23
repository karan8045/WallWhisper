"""Cross-platform media control adapter reporting supported native capabilities."""

from __future__ import annotations

import logging
import shutil
import subprocess
import sys

logger = logging.getLogger(__name__)


class MediaController:
    """Executes native OS media actions where supported, plus reports compatibility."""

    def __init__(self) -> None:
        self.enabled = False
        self._kb = None
        self._key_cls = None
        try:
            from pynput.keyboard import Controller, Key  # type: ignore[import-untyped]
            self._kb = Controller()
            self._key_cls = Key
        except Exception:
            pass

    def supported_commands(self) -> dict[str, bool]:
        has_keys = self._key_cls is not None and hasattr(self._key_cls, "media_play_pause")
        has_playerctl = shutil.which("playerctl") is not None
        has_osascript = sys.platform == "darwin" and shutil.which("osascript") is not None
        return {
            "play_pause": has_keys or has_playerctl or has_osascript,
            "next_track": has_keys or has_playerctl or has_osascript,
            "prev_track": has_keys or has_playerctl or has_osascript,
            "volume_up": has_keys or has_osascript,
            "volume_down": has_keys or has_osascript,
            "mute": has_keys or has_osascript,
        }

    def execute(self, command: str) -> bool:
        if not self.enabled:
            return False
        if self._kb is not None and self._key_cls is not None:
            attr_map = {
                "play_pause": "media_play_pause",
                "next_track": "media_next",
                "prev_track": "media_previous",
                "volume_up": "media_volume_up",
                "volume_down": "media_volume_down",
                "mute": "media_volume_mute",
            }
            attr = attr_map.get(command)
            if attr and hasattr(self._key_cls, attr):
                try:
                    key = getattr(self._key_cls, attr)
                    self._kb.press(key)
                    self._kb.release(key)
                    return True
                except Exception:
                    logger.warning("Media key %s failed; trying OS adapter.", command)

        if sys.platform == "darwin" and shutil.which("osascript"):
            script_map = {
                "volume_up": "set volume output volume ((output volume of (get volume settings)) + 6)",
                "volume_down": "set volume output volume ((output volume of (get volume settings)) - 6)",
                "mute": "set volume output muted not (output muted of (get volume settings))",
            }
            script = script_map.get(command)
            if script:
                try:
                    subprocess.run(["osascript", "-e", script], check=False, timeout=2)
                    return True
                except Exception:
                    pass
        if shutil.which("playerctl"):
            cmd_map = {
                "play_pause": "play-pause",
                "next_track": "next",
                "prev_track": "previous",
            }
            arg = cmd_map.get(command)
            if arg:
                try:
                    subprocess.run(["playerctl", arg], check=False, timeout=2)
                    return True
                except Exception:
                    pass
        return False
