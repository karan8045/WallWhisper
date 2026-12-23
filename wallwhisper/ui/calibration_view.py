"""Surface Calibration view supporting 4-corner picking, auto-rect, ArUco, and saving profiles."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from wallwhisper.core.application import ProcessedFrame, WallWhisperEngine
from wallwhisper.core.config import SurfaceType, get_project_root
from wallwhisper.ui.camera_view import CameraViewWidget
from wallwhisper.ui.components.widgets import Card, section_header
from wallwhisper.vision.marker_tracker import MarkerTracker
from wallwhisper.vision.surface_detector import detect_rectangular_surface


class CalibrationView(QWidget):
    def __init__(self, engine: WallWhisperEngine, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.engine = engine
        self._draft: list[tuple[float, float]] = []
        self._last_frame_bgr = None
        self._markers = MarkerTracker()

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)
        root.addWidget(section_header("Surface Calibration", "Click 4 corners clockwise (TL → TR → BR → BL), auto-detect a rectangle, or lock onto ArUco markers."))

        body = QHBoxLayout()
        body.setSpacing(14)

        self.camera_widget = CameraViewWidget()
        self.camera_widget.set_pick_mode(True)
        self.camera_widget.normalized_clicked.connect(self._on_click_point)
        body.addWidget(self.camera_widget, 3)

        panel = Card()
        panel.setFixedWidth(290)
        pl = QVBoxLayout(panel)
        pl.setContentsMargins(16, 16, 16, 16)
        pl.setSpacing(10)

        self._name = QLineEdit("Desk Surface")
        self._type_combo = QComboBox()
        self._type_combo.addItems([t.value for t in SurfaceType])
        self._mode_combo = QComboBox()
        self._mode_combo.addItems(["trackpad", "keyboard", "drawing", "music", "instruments", "custom_controls", "presentation"])
        self._status = QLabel("Click corner 1 of 4 (Top-Left) on the camera feed.")
        self._status.setWordWrap(True)
        self._status.setObjectName("Muted")

        btn_auto = QPushButton("Auto-Detect Rectangle")
        btn_aruco = QPushButton("Detect ArUco Markers (0–3)")
        btn_sheet = QPushButton("Generate Printable Marker Sheet")
        btn_clear = QPushButton("Clear Points")
        btn_apply = QPushButton("Validate & Save Profile")
        btn_apply.setObjectName("PrimaryButton")

        btn_auto.clicked.connect(self._auto_detect)
        btn_aruco.clicked.connect(self._detect_aruco)
        btn_sheet.clicked.connect(self._generate_sheet)
        btn_clear.clicked.connect(self._clear_points)
        btn_apply.clicked.connect(self._apply_calibration)

        pl.addWidget(QLabel("Surface Name"))
        pl.addWidget(self._name)
        pl.addWidget(QLabel("Surface Type"))
        pl.addWidget(self._type_combo)
        pl.addWidget(QLabel("Assigned Mode"))
        pl.addWidget(self._mode_combo)
        pl.addSpacing(6)
        pl.addWidget(self._status)
        pl.addWidget(btn_auto)
        pl.addWidget(btn_aruco)
        pl.addWidget(btn_sheet)
        pl.addWidget(btn_clear)
        pl.addWidget(btn_apply)
        pl.addStretch()

        body.addWidget(panel)
        root.addLayout(body, 1)

        active = self.engine.calibration.get_active()
        if active:
            self.camera_widget.set_surface_corners(active.corners)

    def on_frame(self, pf: ProcessedFrame) -> None:
        self._last_frame_bgr = pf.frame_bgr
        self.camera_widget.update_frame(pf)

    def _on_click_point(self, nx: float, ny: float) -> None:
        if len(self._draft) >= 4:
            self._draft.clear()
        self._draft.append((nx, ny))
        self.camera_widget.set_draft_corners(self._draft)
        if len(self._draft) < 4:
            labels = ["Top-Left", "Top-Right", "Bottom-Right", "Bottom-Left"]
            self._status.setText(f"Picked {len(self._draft)}/4. Next: {labels[len(self._draft)]}.")
        else:
            self._status.setText("4 corners selected. Click 'Validate & Save Profile'.")

    def _auto_detect(self) -> None:
        if self._last_frame_bgr is None:
            self._status.setText("No camera frame available yet.")
            return
        found = detect_rectangular_surface(self._last_frame_bgr)
        if found is None:
            self._status.setText("No prominent rectangle found. Try clicking corners manually.")
            return
        self._draft = found
        self.camera_widget.set_draft_corners(self._draft)
        self._status.setText("Rectangle detected! Review corners and click Validate & Save.")

    def _detect_aruco(self) -> None:
        if self._last_frame_bgr is None:
            return
        found = self._markers.detect_surface_corners(self._last_frame_bgr)
        if found is None:
            self._status.setText("ArUco markers 0–3 not all visible.")
            return
        self._draft = found
        self.camera_widget.set_draft_corners(self._draft)
        self._status.setText("Locked onto all 4 ArUco markers!")

    def _generate_sheet(self) -> None:
        out = get_project_root() / "assets" / "templates" / "aruco_corners.png"
        res = self._markers.generate_marker_sheet(out)
        if res:
            self._status.setText(f"Saved printable marker sheet to {res.name}")
        else:
            self._status.setText("ArUco module unavailable in this OpenCV build.")

    def _clear_points(self) -> None:
        self._draft.clear()
        self.camera_widget.set_draft_corners([])
        self._status.setText("Points cleared. Click corner 1 of 4 (Top-Left).")

    def _apply_calibration(self) -> None:
        val, surface = self.engine.calibration.set_surface(
            self._draft,
            name=self._name.text().strip() or "Calibrated Surface",
            surface_type=SurfaceType(self._type_combo.currentText()),
            mode=self._mode_combo.currentText(),
        )
        if not val.valid or surface is None:
            QMessageBox.warning(self, "Invalid Calibration", val.reason)
            return
        self.engine.db.upsert_surface_profile(surface.to_profile_dict())
        self.engine.config.active_profile_id = surface.surface_id
        self.engine.db.save_config(self.engine.config)
        self.engine.state.update(
            active_surface_id=surface.surface_id,
            active_surface_name=surface.name,
            calibrated=True,
            drift_warning=False,
        )
        if self._last_frame_bgr is not None:
            self.engine.recalibrator.set_reference(self._last_frame_bgr, surface.corners)
        self.camera_widget.set_surface_corners(surface.corners)
        self.camera_widget.set_draft_corners([])
        self._draft.clear()
        self._status.setText(f"Saved '{surface.name}' (area={val.area:.3f}, cond={val.condition_number:.1f}).")
