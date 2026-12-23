"""Emergency stop controller with optional global hotkey listener."""

from __future__ import annotations

import logging
from typing import Callable

logger = logging.getLogger(__name__)


class EmergencyStopController:
    """Guarantees immediate interaction pause and release of held OS inputs."""

    def __init__(self, on_trigger: Callable[[str], None]) -> None:
        self._on_trigger = on_trigger
        self._listener = None

    def trigger(self, reason: str = "Manual emergency stop") -> None:
        logger.warning("EMERGENCY STOP triggered: %s", reason)
        self._on_trigger(reason)

    def start_global_hotkey(self, combo: str = "<ctrl>+<shift>+<space>") -> bool:
        self.stop_global_hotkey()
        try:
            from pynput import keyboard  # type: ignore[import-untyped]

            def on_activate() -> None:
                self.trigger(f"Global hotkey ({combo})")

            self._listener = keyboard.GlobalHotKeys({combo: on_activate})
            self._listener.start()
            return True
        except Exception as exc:
            logger.info("Global emergency hotkey not active (may require OS accessibility permission): %s", exc)
            self._listener = None
            return False

    def stop_global_hotkey(self) -> None:
        if self._listener is not None:
            try:
                self._listener.stop()
            except Exception:
                pass
            self._listener = None
