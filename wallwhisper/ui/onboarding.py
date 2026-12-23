"""Guided 5-step first-launch onboarding wizard with camera placement diagram."""

from __future__ import annotations

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from wallwhisper.camera.camera_manager import enumerate_cameras
from wallwhisper.core.application import WallWhisperEngine
from wallwhisper.core.config import InteractionMode, SurfaceType
from wallwhisper.ui.components.widgets import Card
from wallwhisper.ui.themes.dark import PALETTE


class _PlacementDiagram(QWidget):
    """Minimal geometric diagram illustrating recommended angled camera placement."""

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumHeight(180)
        self.mode = "table"

    def paintEvent(self, _e: object) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(PALETTE["bg"]))
        w, h = self.width(), self.height()

        # Draw physical surface plane
        p.setPen(QPen(QColor(PALETTE["primary"]), 2.5))
        p.setBrush(QColor(110, 231, 249, 25))
        if self.mode == "wall":
            p.drawRect(int(w * 0.68), int(h * 0.14), 16, int(h * 0.72))
            cam = QPointF(w * 0.25, h * 0.5)
            tgt = QPointF(w * 0.68, h * 0.5)
        else:
            p.drawRoundedRect(int(w * 0.28), int(h * 0.66), int(w * 0.52), 18, 6, 6)
            cam = QPointF(w * 0.22, h * 0.26)
            tgt = QPointF(w * 0.55, h * 0.66)

        # Field of view rays
        p.setPen(QPen(QColor(110, 231, 249, 90), 1.5, Qt.PenStyle.DashLine))
        p.drawLine(cam, tgt + QPointF(-40, 0))
        p.drawLine(cam, tgt + QPointF(40, 0))

        # Camera icon
        p.setPen(QPen(QColor(PALETTE["secondary"]), 2.0))
        p.setBrush(QColor(PALETTE["elevated"]))
        p.drawRoundedRect(int(cam.x() - 18), int(cam.y() - 12), 36, 24, 6, 6)
        p.setPen(QColor(PALETTE["text"]))
        p.drawText(int(cam.x() - 32), int(cam.y() - 20), "Webcam")
        p.setPen(QColor(PALETTE["muted"]))
        p.drawText(int(w * 0.30), int(h * 0.90), "Angled 35°–55° view improves tap/contact estimation vs overhead.")
        p.end()


class OnboardingDialog(QDialog):
    """5-step guided setup: Camera, Position, Surface, Calibration note, Interaction test."""

    def __init__(self, engine: WallWhisperEngine, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.engine = engine
        self.setWindowTitle("Welcome to WallWhisper")
        self.resize(680, 480)
        self._stack = QStackedWidget()
        self._step_label = QLabel("Step 1 of 5")
        self._step_label.setObjectName("Accent")
        self._cam_combo = QComboBox()
        self._surface_combo = QComboBox()
        self._surface_combo.addItems([s.value.title() for s in SurfaceType])
        self._diagram = _PlacementDiagram()
        self._test_hits = 0

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)

        title = QLabel("WallWhisper — Quick Setup")
        title.setObjectName("Title")
        root.addWidget(title)
        root.addWidget(self._step_label)
        root.addWidget(self._stack, 1)

        self._build_steps()

        nav = QHBoxLayout()
        self._btn_skip = QPushButton("Skip Setup")
        self._btn_back = QPushButton("Back")
        self._btn_next = QPushButton("Next")
        self._btn_next.setObjectName("PrimaryButton")
        self._btn_skip.clicked.connect(self._finish)
        self._btn_back.clicked.connect(self._go_back)
        self._btn_next.clicked.connect(self._go_next)
        nav.addWidget(self._btn_skip)
        nav.addStretch()
        nav.addWidget(self._btn_back)
        nav.addWidget(self._btn_next)
        root.addLayout(nav)
        self._update_nav()

    def _build_steps(self) -> None:
        # Step A — Camera Selection
        s1 = Card()
        l1 = QVBoxLayout(s1)
        l1.addWidget(QLabel("Step A — Select Camera"))
        desc1 = QLabel("Choose a built-in, USB, or Continuity/phone webcam. Everything runs locally.")
        desc1.setObjectName("Muted")
        l1.addWidget(desc1)
        btn_scan = QPushButton("Scan Available Cameras")
        btn_scan.clicked.connect(self._scan_cameras)
        l1.addWidget(self._cam_combo)
        l1.addWidget(btn_scan)
        l1.addStretch()
        self._scan_cameras()
        self._stack.addWidget(s1)

        # Step B — Camera Position
        s2 = Card()
        l2 = QVBoxLayout(s2)
        l2.addWidget(QLabel("Step B — Recommended Camera Position"))
        tip = QLabel("A side-oblique angled view (35°–55°) gives the strongest visual cues for contact estimation. Overhead views excel for 2D position tracking, while Pinch or Dwell works reliably from any angle.")
        tip.setObjectName("Muted")
        tip.setWordWrap(True)
        l2.addWidget(tip)
        l2.addWidget(self._diagram, 1)
        self._stack.addWidget(s2)

        # Step C — Surface Selection
        s3 = Card()
        l3 = QVBoxLayout(s3)
        l3.addWidget(QLabel("Step C — Select Your Physical Surface"))
        d3 = QLabel("Choose the primary flat surface you want to transform into an interface.")
        d3.setObjectName("Muted")
        l3.addWidget(d3)
        l3.addWidget(self._surface_combo)
        l3.addStretch()
        self._stack.addWidget(s3)

        # Step D — Calibration Guide
        s4 = Card()
        l4 = QVBoxLayout(s4)
        l4.addWidget(QLabel("Step D — Four-Corner Calibration"))
        d4 = QLabel(
            "After finishing setup, open Surface Calibration and pick 4 corners clockwise:\n\n"
            "  1. Top-Left   →   2. Top-Right   →   3. Bottom-Right   →   4. Bottom-Left\n\n"
            "You can also use Auto-Detect Rectangle or printed ArUco markers (IDs 0–3)."
        )
        d4.setObjectName("Muted")
        d4.setWordWrap(True)
        l4.addWidget(d4)
        l4.addStretch()
        self._stack.addWidget(s4)

        # Step E — Interaction Test
        s5 = Card()
        l5 = QVBoxLayout(s5)
        l5.addWidget(QLabel("Step E — Choose Default Interaction Mode"))
        d5 = QLabel(
            "Recommended starting mode: Pinch-to-Click (most reliable across all cameras & lighting).\n"
            "You can switch anytime to Monocular Contact Fusion, Hover / Dwell, or Audio-Assisted Tap."
        )
        d5.setObjectName("Muted")
        d5.setWordWrap(True)
        l5.addWidget(d5)
        row = QHBoxLayout()
        for label, mode in [
            ("Pinch-to-Click (Recommended)", InteractionMode.PINCH),
            ("Hover / Dwell", InteractionMode.HOVER_DWELL),
            ("Monocular Contact", InteractionMode.MONOCULAR_CONTACT),
        ]:
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, m=mode: self.engine.set_interaction_mode(m))
            row.addWidget(b)
        l5.addLayout(row)
        l5.addStretch()
        self._stack.addWidget(s5)

    def _scan_cameras(self) -> None:
        self._cam_combo.clear()
        cams = enumerate_cameras(max_index=4)
        if not cams:
            self._cam_combo.addItem("Diagnostic Synthetic Feed (No webcam detected)", -1)
        else:
            for c in cams:
                res = ", ".join(f"{w}x{h}" for w, h in c.supported_resolutions)
                self._cam_combo.addItem(f"{c.name} [{res}]", c.index)

    def _update_nav(self) -> None:
        idx = self._stack.currentIndex()
        self._step_label.setText(f"Step {idx + 1} of 5")
        self._btn_back.setEnabled(idx > 0)
        self._btn_next.setText("Launch WallWhisper" if idx == 4 else "Next")

    def _go_back(self) -> None:
        self._stack.setCurrentIndex(max(0, self._stack.currentIndex() - 1))
        self._update_nav()

    def _go_next(self) -> None:
        idx = self._stack.currentIndex()
        if idx == 2:
            self._diagram.mode = self._surface_combo.currentText().lower()
        if idx >= 4:
            self._finish()
            return
        self._stack.setCurrentIndex(idx + 1)
        self._update_nav()

    def _finish(self) -> None:
        cam_idx = self._cam_combo.currentData()
        if isinstance(cam_idx, int) and cam_idx >= 0:
            self.engine.config.camera.device_index = cam_idx
        self.engine.config.active_surface_type = SurfaceType(self._surface_combo.currentText().lower())
        self.engine.config.onboarding_completed = True
        self.engine.db.save_config(self.engine.config)
        self.accept()
