"""Virtual Trackpad view with safe internal cursor sandbox and Absolute/Relative mode toggles."""

from __future__ import annotations

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QSlider, QVBoxLayout, QWidget

from wallwhisper.core.application import WallWhisperEngine
from wallwhisper.ui.components.widgets import Card, MetricTile, section_header
from wallwhisper.ui.themes.dark import PALETTE


class _TrackpadSandbox(QWidget):
    def __init__(self, engine: WallWhisperEngine) -> None:
        super().__init__()
        self.engine = engine
        self.setMinimumHeight(280)

    def paintEvent(self, _e: object) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(PALETTE["bg"]))
        w, h = self.width(), self.height()

        p.setPen(QPen(QColor(PALETTE["border"]), 1.5, Qt.PenStyle.DashLine))
        p.drawRoundedRect(12, 12, w - 24, h - 24, 14, 14)

        nx, ny = self.engine.trackpad.cursor_norm
        cx, cy = 12 + nx * (w - 24), 12 + ny * (h - 24)
        color = QColor(PALETTE["success"]) if self.engine.trackpad.is_dragging else QColor(PALETTE["primary"])
        p.setBrush(QColor(color.red(), color.green(), color.blue(), 45))
        p.setPen(QPen(color, 2.0))
        p.drawEllipse(QPointF(cx, cy), 18, 18)
        p.setBrush(color)
        p.drawEllipse(QPointF(cx, cy), 5, 5)
        p.setPen(QColor(PALETTE["muted"]))
        p.setFont(QFont("Inter", 11))
        p.drawText(26, 36, "Safe Virtual Trackpad Test Surface (OS mouse moves only when System Control is ON)")
        p.end()


class TrackpadView(QWidget):
    def __init__(self, engine: WallWhisperEngine, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.engine = engine
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)
        root.addWidget(section_header("Virtual Trackpad", "Turn any calibrated desk or surface into a precision Absolute or Relative trackpad."))

        metrics = QHBoxLayout()
        self._m_action = MetricTile("Last Action", "Ready")
        self._m_clicks = MetricTile("Clicks (Session)", "0", PALETTE["success"])
        self._m_mode = MetricTile("Mode", "Relative", PALETTE["secondary"])
        metrics.addWidget(self._m_action)
        metrics.addWidget(self._m_clicks)
        metrics.addWidget(self._m_mode)
        root.addLayout(metrics)

        controls = QHBoxLayout()
        cb_rel = QCheckBox("Relative Mode (Laptop-style)")
        cb_rel.setChecked(engine.trackpad.settings.relative_mode)
        cb_rel.toggled.connect(self._toggle_rel)
        cb_prec = QCheckBox("Precision Mode")
        cb_prec.toggled.connect(lambda c: setattr(engine.trackpad.settings, "precision_mode", c))
        sens = QSlider(Qt.Orientation.Horizontal)
        sens.setRange(5, 40)
        sens.setValue(int(engine.trackpad.settings.sensitivity * 10))
        sens.setFixedWidth(140)
        sens.valueChanged.connect(lambda v: setattr(engine.trackpad.settings, "sensitivity", v / 10.0))
        controls.addWidget(cb_rel)
        controls.addWidget(cb_prec)
        controls.addWidget(QLabel("Sensitivity:"))
        controls.addWidget(sens)
        controls.addStretch()
        root.addLayout(controls)

        card = Card()
        cl = QVBoxLayout(card)
        self._sandbox = _TrackpadSandbox(engine)
        cl.addWidget(self._sandbox)
        root.addWidget(card, 1)

    def _toggle_rel(self, checked: bool) -> None:
        self.engine.trackpad.settings.relative_mode = checked
        self._m_mode.set_value("Relative" if checked else "Absolute", PALETTE["secondary"])

    def refresh(self) -> None:
        self._m_action.set_value(self.engine.trackpad.last_action)
        self._m_clicks.set_value(str(self.engine.trackpad.click_count), PALETTE["success"])
        self._sandbox.update()
