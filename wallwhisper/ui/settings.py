"""Settings view for camera, interaction mode, smoothing, microphone consent, and privacy."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from wallwhisper.camera.camera_manager import enumerate_cameras
from wallwhisper.core.application import WallWhisperEngine
from wallwhisper.core.config import InteractionMode, SmoothingMethod
from wallwhisper.ui.components.widgets import Card, section_header


class SettingsView(QWidget):
    def __init__(self, engine: WallWhisperEngine, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.engine = engine

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)
        root.addWidget(section_header("Settings & Privacy", "Configure camera, interaction mode, adaptive smoothing, optional microphone tap fusion, and local data."))

        cam_card = Card()
        form1 = QFormLayout(cam_card)
        self._cam_combo = QComboBox()
        self._res_combo = QComboBox()
        self._res_combo.addItems(["640x480", "1280x720", "1920x1080"])
        self._res_combo.setCurrentText(f"{engine.config.camera.width}x{engine.config.camera.height}")
        self._cb_mirror = QCheckBox("Mirror camera horizontally")
        self._cb_mirror.setChecked(engine.config.camera.mirror)
        self._cb_mirror.toggled.connect(engine.set_mirror)

        row_cam = QHBoxLayout()
        row_cam.addWidget(self._cam_combo, 1)
        btn_scan = QPushButton("Scan")
        btn_scan.clicked.connect(self._scan_cams)
        btn_apply_cam = QPushButton("Switch Camera")
        btn_apply_cam.setObjectName("PrimaryButton")
        btn_apply_cam.clicked.connect(self._apply_camera)
        row_cam.addWidget(btn_scan)
        row_cam.addWidget(btn_apply_cam)
        form1.addRow("Camera Device:", row_cam)
        form1.addRow("Resolution:", self._res_combo)
        form1.addRow("", self._cb_mirror)
        root.addWidget(cam_card)

        int_card = Card()
        form2 = QFormLayout(int_card)
        self._mode_combo = QComboBox()
        for m in InteractionMode:
            self._mode_combo.addItem(m.value, m)
        idx = self._mode_combo.findData(engine.config.contact.interaction_mode)
        if idx >= 0:
            self._mode_combo.setCurrentIndex(idx)
        self._mode_combo.currentIndexChanged.connect(self._change_mode)

        self._smooth_combo = QComboBox()
        for s in SmoothingMethod:
            self._smooth_combo.addItem(s.value, s)
        self._dwell_spin = QDoubleSpinBox()
        self._dwell_spin.setRange(0.2, 3.0)
        self._dwell_spin.setSingleStep(0.05)
        self._dwell_spin.setValue(engine.config.contact.dwell_duration_s)
        self._dwell_spin.valueChanged.connect(lambda v: setattr(engine.config.contact, "dwell_duration_s", float(v)))

        self._cb_mic = QCheckBox("Enable Audio-Assisted Tap Detection (local only, never recorded)")
        self._cb_mic.setChecked(engine.config.safety.microphone_permission_granted)
        self._cb_mic.toggled.connect(self._toggle_mic)

        form2.addRow("Interaction Mode:", self._mode_combo)
        form2.addRow("Smoothing Filter:", self._smooth_combo)
        form2.addRow("Dwell Duration (s):", self._dwell_spin)
        form2.addRow("Microphone Consent:", self._cb_mic)
        root.addWidget(int_card)

        priv_card = Card()
        pl = QVBoxLayout(priv_card)
        pl.addWidget(QLabel("Privacy & Platform Notes"))
        note = QLabel(
            f"OS: {engine.capabilities.os_version} ({engine.capabilities.architecture})\n"
            f"Camera: {engine.capabilities.camera_permission_note}\n"
            f"Accessibility: {engine.capabilities.accessibility_note}\n"
            "All processing stays strictly on this machine. No cloud calls, no camera recording, no keylogging."
        )
        note.setWordWrap(True)
        note.setObjectName("Muted")
        pl.addWidget(note)
        btn_wipe = QPushButton("Delete All Local Calibration & Profile Data")
        btn_wipe.setObjectName("DangerButton")
        btn_wipe.clicked.connect(self._wipe_data)
        pl.addWidget(btn_wipe)
        root.addWidget(priv_card)
        root.addStretch()
        self._scan_cams()

    def _scan_cams(self) -> None:
        self._cam_combo.clear()
        cams = enumerate_cameras(max_index=4)
        for c in cams:
            self._cam_combo.addItem(c.name, c.index)
        self._cam_combo.addItem("Diagnostic Synthetic Feed (No Webcam)", -1)

    def _apply_camera(self) -> None:
        idx = self._cam_combo.currentData()
        w, h = [int(v) for v in self._res_combo.currentText().split("x")]
        if idx == -1:
            self.engine.switch_camera(0, w, h, synthetic=True)
        elif isinstance(idx, int):
            self.engine.switch_camera(idx, w, h, synthetic=False)

    def _change_mode(self) -> None:
        mode = self._mode_combo.currentData()
        if isinstance(mode, InteractionMode):
            self.engine.set_interaction_mode(mode)

    def _toggle_mic(self, checked: bool) -> None:
        ok = self.engine.set_microphone_enabled(checked)
        if checked and not ok:
            QMessageBox.information(self, "Microphone Unavailable", "Could not open microphone input. Check OS permissions.")
            self._cb_mic.setChecked(False)

    def _wipe_data(self) -> None:
        ans = QMessageBox.question(self, "Delete Local Data", "Permanently delete all saved calibrations, gestures, models, and settings?")
        if ans == QMessageBox.StandardButton.Yes:
            self.engine.calibration.clear()
            self.engine.db.wipe_all_user_data()
            self.engine.state.update(calibrated=False, active_surface_name="Uncalibrated", active_surface_id=None)
