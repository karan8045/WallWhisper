"""Full-screen Live Vision monitor with individually toggleable overlays."""

from __future__ import annotations

from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from wallwhisper.core.application import ProcessedFrame, WallWhisperEngine
from wallwhisper.ui.camera_view import CameraViewWidget
from wallwhisper.ui.components.widgets import Card, section_header


class LiveVisionView(QWidget):
    def __init__(self, engine: WallWhisperEngine, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.engine = engine

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(10)
        root.addWidget(section_header("Live Vision", "Real-time hand skeleton, contact confidence, surface boundaries, and presentation mode."))

        body = QHBoxLayout()
        body.setSpacing(12)

        self.camera_widget = CameraViewWidget()
        body.addWidget(self.camera_widget, 1)

        panel = Card()
        panel.setFixedWidth(220)
        pl = QVBoxLayout(panel)
        pl.setContentsMargins(14, 14, 14, 14)
        pl.setSpacing(8)

        toggles = [
            ("Hand Skeleton", "show_skeleton"),
            ("Fingertip Markers", "show_fingertips"),
            ("Palm Orientation", "show_palm_orientation"),
            ("Contact Confidence", "show_confidence"),
            ("Surface Bounds", "show_surface_bounds"),
            ("Motion Vectors", "show_motion_vectors"),
            ("Status Badge", "show_status_badge"),
            ("Presentation Mode", "presentation_mode"),
        ]
        for label, attr in toggles:
            cb = QCheckBox(label)
            cb.setChecked(bool(getattr(self.engine.config.overlays, attr)))
            cb.toggled.connect(lambda checked, a=attr: self._set_overlay(a, checked))
            pl.addWidget(cb)

        btn_mirror = QPushButton("Toggle Mirroring")
        btn_mirror.clicked.connect(lambda: self.engine.set_mirror(not self.engine.config.camera.mirror))
        pl.addSpacing(8)
        pl.addWidget(btn_mirror)
        pl.addStretch()

        self._panel = panel
        body.addWidget(panel)
        root.addLayout(body, 1)

    def _set_overlay(self, attr: str, checked: bool) -> None:
        setattr(self.engine.config.overlays, attr, checked)
        setattr(self.camera_widget.overlays, attr, checked)
        self.camera_widget.update()

    def on_frame(self, pf: ProcessedFrame) -> None:
        active = self.engine.calibration.get_active()
        if active:
            self.camera_widget.set_surface_corners(active.corners)
        self.camera_widget.update_frame(pf)
