"""Invisible Keyboard interactive view with multiple layouts and safe internal test editor."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QMouseEvent, QPainter, QPen
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QPushButton, QTextEdit, QVBoxLayout, QWidget

from wallwhisper.core.application import WallWhisperEngine
from wallwhisper.interactions.keyboard import VirtualKeyboardEngine
from wallwhisper.ui.components.widgets import Card, section_header
from wallwhisper.ui.themes.dark import PALETTE


class _KeyboardSurface(QWidget):
    def __init__(self, kb_engine: VirtualKeyboardEngine, on_change: object) -> None:
        super().__init__()
        self.kb_engine = kb_engine
        self._on_change = on_change
        self.setMinimumHeight(250)
        self.setMouseTracking(True)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        nx = event.position().x() / max(1, self.width())
        ny = event.position().y() / max(1, self.height())
        self.kb_engine.update_hover(nx, ny)
        self.update()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        nx = event.position().x() / max(1, self.width())
        ny = event.position().y() / max(1, self.height())
        if self.kb_engine.press_at(nx, ny) and callable(self._on_change):
            self._on_change()
        self.update()

    def paintEvent(self, _e: object) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(PALETTE["bg"]))
        w, h = self.width(), self.height()

        for key in self.kb_engine.keys:
            rect = QRectF(key.x * w, key.y * h, key.w * w, key.h * h)
            is_hover = key.label == self.kb_engine.hovered_key
            is_last = key.label == self.kb_engine.last_pressed
            fill = QColor(110, 231, 249, 55) if is_last else (QColor(PALETTE["elevated"]) if is_hover else QColor(PALETTE["surface"]))
            border = QColor(PALETTE["primary"]) if (is_hover or is_last) else QColor(PALETTE["border"])
            p.setBrush(fill)
            p.setPen(QPen(border, 1.5 if is_hover else 1.0))
            p.drawRoundedRect(rect, 8, 8)
            p.setPen(QColor(PALETTE["text"]))
            p.setFont(QFont("Inter", 11, QFont.Weight.DemiBold))
            p.drawText(rect, Qt.AlignmentFlag.AlignCenter, key.label)
        p.end()


class KeyboardView(QWidget):
    def __init__(self, engine: WallWhisperEngine, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.engine = engine
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)
        root.addWidget(section_header("Virtual Keyboard", "Project or align keys onto any desk/notebook. Uses an internal test editor until OS-wide control is explicitly enabled."))

        top = QHBoxLayout()
        self._layout_combo = QComboBox()
        self._layout_combo.addItems(["qwerty", "compact", "numpad", "calculator", "shortcuts"])
        self._layout_combo.currentTextChanged.connect(self._change_layout)
        self._sugg = QLabel("Suggestions: —")
        self._sugg.setObjectName("Accent")
        btn_clear = QPushButton("Clear Buffer")
        btn_clear.clicked.connect(self._clear)
        top.addWidget(QLabel("Layout:"))
        top.addWidget(self._layout_combo)
        top.addSpacing(12)
        top.addWidget(self._sugg)
        top.addStretch()
        top.addWidget(btn_clear)
        root.addLayout(top)

        self._editor = QTextEdit()
        self._editor.setPlaceholderText("Virtual keyboard test output appears here (never logged or uploaded).")
        self._editor.setMaximumHeight(95)
        root.addWidget(self._editor)

        self._surface = _KeyboardSurface(engine.vkeyboard, self._sync_editor)
        card = Card()
        cl = QVBoxLayout(card)
        cl.setContentsMargins(8, 8, 8, 8)
        cl.addWidget(self._surface)
        root.addWidget(card, 1)

    def _change_layout(self, name: str) -> None:
        self.engine.vkeyboard.set_layout(name)
        self._surface.update()

    def _clear(self) -> None:
        self.engine.vkeyboard.text_buffer = ""
        self._sync_editor()

    def _sync_editor(self) -> None:
        self._editor.setPlainText(self.engine.vkeyboard.text_buffer)
        sug = self.engine.vkeyboard.suggestions()
        self._sugg.setText("Suggestions: " + (", ".join(sug) if sug else "—"))

    def refresh(self) -> None:
        self._sync_editor()
        self._surface.update()
