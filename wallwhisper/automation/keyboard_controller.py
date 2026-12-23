"""OS keyboard automation wrapper (never logs typed text; disabled by default)."""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


class KeyboardController:
    """Executes explicit user-enabled key presses and shortcuts via pynput."""

    def __init__(self) -> None:
        self.enabled = False
        self._kb = None
        self._key_cls = None
        self._init_backend()

    def _init_backend(self) -> None:
        try:
            from pynput.keyboard import Controller, Key  # type: ignore[import-untyped]
            self._kb = Controller()
            self._key_cls = Key
        except Exception as exc:
            logger.warning("pynput keyboard backend unavailable: %s", exc)

    @property
    def available(self) -> bool:
        return self._kb is not None

    def type_text(self, text: str) -> None:
        if not self.enabled or self._kb is None or not text:
            return
        try:
            self._kb.type(text)
        except Exception:
            logger.exception("Keyboard type failed.")

    def tap_key(self, key_name: str) -> None:
        if not self.enabled or self._kb is None or self._key_cls is None:
            return
        name = key_name.lower()
        mapping = {
            "enter": self._key_cls.enter,
            "return": self._key_cls.enter,
            "space": self._key_cls.space,
            "backspace": self._key_cls.backspace,
            "tab": self._key_cls.tab,
            "esc": self._key_cls.esc,
            "escape": self._key_cls.esc,
            "left": self._key_cls.left,
            "right": self._key_cls.right,
            "up": self._key_cls.up,
            "down": self._key_cls.down,
        }
        key_obj = mapping.get(name)
        try:
            if key_obj is not None:
                self._kb.press(key_obj)
                self._kb.release(key_obj)
            elif len(key_name) == 1:
                self._kb.press(key_name)
                self._kb.release(key_name)
        except Exception:
            logger.exception("Failed tapping key %s", key_name)

    def send_shortcut(self, keys: list[str]) -> None:
        if not self.enabled or self._kb is None or self._key_cls is None or not keys:
            return
        mod_map = {
            "ctrl": self._key_cls.ctrl,
            "cmd": self._key_cls.cmd,
            "alt": self._key_cls.alt,
            "shift": self._key_cls.shift,
        }
        pressed = []
        try:
            for k in keys:
                obj = mod_map.get(k.lower(), k)
                self._kb.press(obj)
                pressed.append(obj)
        finally:
            for obj in reversed(pressed):
                try:
                    self._kb.release(obj)
                except Exception:
                    pass

    def release_all(self) -> None:
        if self._kb is None or self._key_cls is None:
            return
        for mod in (self._key_cls.ctrl, self._key_cls.cmd, self._key_cls.alt, self._key_cls.shift):
            try:
                self._kb.release(mod)
            except Exception:
                pass
