"""Presentation remote mapping physical taps/swipes to slide navigation."""

from __future__ import annotations

from wallwhisper.automation.keyboard_controller import KeyboardController


class PresentationController:
    """Controls presentations safely via explicit KeyboardController."""

    def __init__(self, kb: KeyboardController) -> None:
        self.kb = kb
        self.slide_number = 1

    def next_slide(self) -> None:
        self.slide_number += 1
        self.kb.tap_key("right")

    def prev_slide(self) -> None:
        self.slide_number = max(1, self.slide_number - 1)
        self.kb.tap_key("left")

    def start(self) -> None:
        self.kb.send_shortcut(["cmd", "shift", "enter"])

    def exit(self) -> None:
        self.kb.tap_key("escape")
