"""Card widgets, metric tiles, and geometric icon helpers."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget

from wallwhisper.ui.themes.dark import PALETTE


class Card(QFrame):
    def __init__(self, elevated: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("ElevatedCard" if elevated else "Card")


class MetricTile(Card):
    """Compact metric readout tile for diagnostics and live telemetry."""

    def __init__(self, label: str, value: str = "—", accent: str = PALETTE["primary"]) -> None:
        super().__init__(elevated=True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(4)
        self._label = QLabel(label)
        self._label.setObjectName("Muted")
        self._label.setStyleSheet("font-size: 11px; background: transparent;")
        self._value = QLabel(value)
        self._value.setStyleSheet(f"font-size: 20px; font-weight: 700; color: {accent}; background: transparent;")
        self._value.setAlignment(Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self._label)
        layout.addWidget(self._value)

    def set_value(self, text: str, color: str | None = None) -> None:
        self._value.setText(text)
        if color:
            self._value.setStyleSheet(f"font-size: 20px; font-weight: 700; color: {color}; background: transparent;")


def section_header(title: str, subtitle: str = "") -> QWidget:
    box = QWidget()
    box.setStyleSheet("background: transparent;")
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 4)
    lay.setSpacing(2)
    t = QLabel(title)
    t.setObjectName("Title")
    lay.addWidget(t)
    if subtitle:
        s = QLabel(subtitle)
        s.setObjectName("Muted")
        s.setWordWrap(True)
        lay.addWidget(s)
    return box
