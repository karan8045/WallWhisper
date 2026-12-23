"""Custom Control Panel Editor with presets, interactive preview, and Paper Mode detection."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QMouseEvent, QPainter, QPen
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

from wallwhisper.core.application import ProcessedFrame, WallWhisperEngine
from wallwhisper.interactions.custom_controls import ControlComponent, preset_panel
from wallwhisper.ui.components.widgets import Card, section_header
from wallwhisper.ui.themes.dark import PALETTE
from wallwhisper.vision.paper_detector import PaperInterfaceDetector


class _PanelCanvas(QWidget):
    def __init__(self, engine: WallWhisperEngine, on_update: object) -> None:
        super().__init__()
        self.engine = engine
        self._on_update = on_update
        self.setMinimumHeight(290)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        nx = event.position().x() / max(1, self.width())
        ny = event.position().y() / max(1, self.height())
        self.engine.control_panel.interact(nx, ny, execute_action=True)
        if callable(self._on_update):
            self._on_update()
        self.update()

    def paintEvent(self, _e: object) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(PALETTE["bg"]))
        w, h = self.width(), self.height()

        for c in self.engine.control_panel.components:
            r = QRectF(c.x * w, c.y * h, c.w * w, c.h * h)
            active = c.toggled
            border = QColor(PALETTE["success"] if active else PALETTE["primary"])
            p.setBrush(QColor(17, 21, 29, 220))
            p.setPen(QPen(border, 1.8))
            p.drawRoundedRect(r, 10, 10)
            if c.kind == "slider":
                fill_r = QRectF(r.left() + 4, r.top() + 4, (r.width() - 8) * c.value, r.height() - 8)
                p.setBrush(QColor(110, 231, 249, 80))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawRoundedRect(fill_r, 6, 6)
            p.setPen(QColor(PALETTE["text"]))
            p.setFont(QFont("Inter", 11, QFont.Weight.DemiBold))
            extra = f"\n{int(c.value * 100)}%" if c.kind == "slider" else (f"\n{'ON' if c.toggled else 'OFF'}" if c.kind == "toggle" else "")
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, c.label + extra)
        p.end()


class ControlEditorView(QWidget):
    def __init__(self, engine: WallWhisperEngine, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.engine = engine
        self._last_frame = None
        self._paper = PaperInterfaceDetector()

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)
        root.addWidget(section_header("Custom Controls & Paper Mode", "Design programmable surface panels using allowlisted actions, or detect hand-drawn shapes on paper."))

        bar = QHBoxLayout()
        self._preset_combo = QComboBox()
        self._preset_combo.addItems(["productivity", "video", "presentation"])
        btn_load = QPushButton("Load Preset")
        btn_load.clicked.connect(self._load_preset)
        btn_paper = QPushButton("Scan Paper Mode")
        btn_paper.setObjectName("SecondaryButton")
        btn_paper.clicked.connect(self._scan_paper)
        self._status = QLabel("Click any control below to test safely.")
        self._status.setObjectName("Accent")
        bar.addWidget(QLabel("Preset:"))
        bar.addWidget(self._preset_combo)
        bar.addWidget(btn_load)
        bar.addWidget(btn_paper)
        bar.addStretch()
        bar.addWidget(self._status)
        root.addLayout(bar)

        add_bar = QHBoxLayout()
        self._new_label = QLineEdit("New Control")
        self._new_kind = QComboBox()
        self._new_kind.addItems(["button", "toggle", "slider", "xy_pad"])
        self._new_action = QComboBox()
        for a in engine.actions.list_actions():
            self._new_action.addItem(a.label, a.action_id)
        btn_add = QPushButton("Add Control")
        btn_add.setObjectName("PrimaryButton")
        btn_add.clicked.connect(self._add_control)
        add_bar.addWidget(self._new_label)
        add_bar.addWidget(self._new_kind)
        add_bar.addWidget(self._new_action)
        add_bar.addWidget(btn_add)
        root.addLayout(add_bar)

        card = Card()
        cl = QVBoxLayout(card)
        self._canvas = _PanelCanvas(engine, lambda: self._status.setText(engine.control_panel.last_triggered))
        cl.addWidget(self._canvas)
        root.addWidget(card, 1)

    def on_frame(self, pf: ProcessedFrame) -> None:
        self._last_frame = pf.frame_bgr

    def _load_preset(self) -> None:
        self.engine.control_panel.components = preset_panel(self._preset_combo.currentText())
        self._status.setText(f"Loaded '{self._preset_combo.currentText()}' preset.")
        self._canvas.update()

    def _add_control(self) -> None:
        n = len(self.engine.control_panel.components)
        c = ControlComponent(
            kind=self._new_kind.currentText(),
            label=self._new_label.text().strip() or f"Control {n + 1}",
            x=0.06 + (n % 3) * 0.30,
            y=0.08 + ((n // 3) % 3) * 0.28,
            w=0.25,
            h=0.20,
            action_id=str(self._new_action.currentData()),
        )
        self.engine.control_panel.components.append(c)
        self._canvas.update()

    def _scan_paper(self) -> None:
        if self._last_frame is None:
            self._status.setText("No camera frame available.")
            return
        detected = self._paper.detect(self._last_frame)
        if not detected:
            self._status.setText("No paper shapes detected. Hold high-contrast drawing in frame.")
            return
        self.engine.control_panel.components = [
            ControlComponent(
                kind="slider" if d.shape == "slider_line" else "button",
                label=d.suggested_label,
                x=d.norm_x,
                y=d.norm_y,
                w=d.norm_w,
                h=d.norm_h,
                action_id=d.suggested_action,
            )
            for d in detected[:12]
        ]
        self._status.setText(f"Paper Mode detected {len(detected)} region(s). Review before enabling OS actions.")
        self._canvas.update()
