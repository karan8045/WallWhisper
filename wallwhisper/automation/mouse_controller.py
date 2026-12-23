"""OS mouse automation wrapper with strict safety gate and automatic button release."""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


class MouseController:
    """Wraps pynput mouse control; inert unless system_control_enabled is explicitly True."""

    def __init__(self) -> None:
        self.enabled = False
        self._mouse = None
        self._button_cls = None
        self._left_held = False
        self._init_backend()

    def _init_backend(self) -> None:
        try:
            from pynput.mouse import Button, Controller  # type: ignore[import-untyped]
            self._mouse = Controller()
            self._button_cls = Button
        except Exception as exc:
            logger.warning("pynput mouse backend unavailable: %s", exc)

    @property
    def available(self) -> bool:
        return self._mouse is not None

    def move_to(self, x: int, y: int) -> None:
        if not self.enabled or self._mouse is None:
            return
        try:
            self._mouse.position = (int(x), int(y))
        except Exception:
            logger.exception("Mouse move failed.")

    def move_by(self, dx: float, dy: float) -> None:
        if not self.enabled or self._mouse is None:
            return
        try:
            self._mouse.move(dx, dy)
        except Exception:
            logger.exception("Mouse relative move failed.")

    def press_left(self) -> None:
        if not self.enabled or self._mouse is None or self._button_cls is None:
            return
        if not self._left_held:
            self._mouse.press(self._button_cls.left)
            self._left_held = True

    def release_left(self) -> None:
        if self._mouse is None or self._button_cls is None:
            self._left_held = False
            return
        if self._left_held:
            try:
                self._mouse.release(self._button_cls.left)
            except Exception:
                logger.exception("Failed releasing left mouse button.")
            finally:
                self._left_held = False

    def click_left(self, count: int = 1) -> None:
        if not self.enabled or self._mouse is None or self._button_cls is None:
            return
        self._mouse.click(self._button_cls.left, count)

    def click_right(self) -> None:
        if not self.enabled or self._mouse is None or self._button_cls is None:
            return
        self._mouse.click(self._button_cls.right, 1)

    def scroll(self, dx: float, dy: float) -> None:
        if not self.enabled or self._mouse is None:
            return
        self._mouse.scroll(dx, dy)

    def release_all(self) -> None:
        self.release_left()
