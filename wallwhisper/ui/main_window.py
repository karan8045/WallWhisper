"""Main WallWhisper desktop window with 13-view sidebar, live header safety controls, and Escape stop."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QCloseEvent, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from wallwhisper.core.application import ProcessedFrame, WallWhisperEngine
from wallwhisper.core.config import AppMode
from wallwhisper.ui.calibration_view import CalibrationView
from wallwhisper.ui.camera_view import CameraViewWidget
from wallwhisper.ui.components.widgets import Card, MetricTile, section_header
from wallwhisper.ui.control_editor import ControlEditorView
from wallwhisper.ui.diagnostics import DiagnosticsView
from wallwhisper.ui.drawing_studio import DrawingStudioView
from wallwhisper.ui.gesture_studio import GestureStudioView
from wallwhisper.ui.instruments_view import InstrumentsView
from wallwhisper.ui.keyboard_view import KeyboardView
from wallwhisper.ui.live_vision import LiveVisionView
from wallwhisper.ui.music_view import MusicView
from wallwhisper.ui.onboarding import OnboardingDialog
from wallwhisper.ui.profiles_view import ProfilesView
from wallwhisper.ui.settings import SettingsView
from wallwhisper.ui.themes.dark import DARK_QSS, PALETTE
from wallwhisper.ui.trackpad_view import TrackpadView


class _HomeView(QWidget):
    def __init__(self, engine: WallWhisperEngine, navigate_cb: object) -> None:
        super().__init__()
        self.engine = engine
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(14)
        root.addWidget(section_header("WallWhisper", "Your surroundings are your interface. Local-first real-time computer vision workspace."))

        top_row = QHBoxLayout()
        self.camera_preview = CameraViewWidget()
        self.camera_preview.setMinimumHeight(250)
        top_row.addWidget(self.camera_preview, 3)

        status_col = QVBoxLayout()
        self._m_cam = MetricTile("Camera", "Starting…")
        self._m_mode = MetricTile("Interaction Mode", engine.config.contact.interaction_mode.value, PALETTE["secondary"])
        self._m_hands = MetricTile("Hands Tracked", "0", PALETTE["success"])
        self._m_surface = MetricTile("Active Surface", "Uncalibrated", PALETTE["warning"])
        for t in (self._m_cam, self._m_mode, self._m_hands, self._m_surface):
            status_col.addWidget(t)
        top_row.addLayout(status_col, 1)
        root.addLayout(top_row, 1)

        quick = QGridLayout()
        quick.setSpacing(10)
        cards = [
            ("Calibrate Surface", "Define a desk, wall, or notebook plane", AppMode.CALIBRATION),
            ("Drawing Studio", "Draw with fingertips & export SVG/PNG", AppMode.DRAWING),
            ("Virtual Trackpad", "Control cursor safely or OS-wide", AppMode.TRACKPAD),
            ("Virtual Keyboard", "Invisible QWERTY, numpad, or shortcuts", AppMode.KEYBOARD),
            ("Virtual Instruments", "Piano, drums, XY synth & strings", AppMode.INSTRUMENTS),
            ("Custom Controls", "Programmable panels & Paper Mode", AppMode.CUSTOM_CONTROLS),
        ]
        for idx, (title, sub, mode) in enumerate(cards):
            c = Card(elevated=True)
            cl = QVBoxLayout(c)
            t = QLabel(title)
            t.setObjectName("SectionTitle")
            s = QLabel(sub)
            s.setObjectName("Muted")
            s.setWordWrap(True)
            b = QPushButton("Open")
            b.clicked.connect(lambda _=False, m=mode: navigate_cb(m) if callable(navigate_cb) else None)
            cl.addWidget(t)
            cl.addWidget(s)
            cl.addWidget(b)
            quick.addWidget(c, idx // 3, idx % 3)
        root.addLayout(quick)

    def refresh(self) -> None:
        snap = self.engine.state.snapshot()
        self._m_cam.set_value("Synthetic" if snap.synthetic_mode else ("Live" if snap.camera_active else "Off"), PALETTE["warning"] if snap.synthetic_mode else PALETTE["primary"])
        self._m_mode.set_value(snap.interaction_mode.value.replace("_", " ").title(), PALETTE["secondary"])
        self._m_hands.set_value(str(snap.hands_detected), PALETTE["success"] if snap.hands_detected else PALETTE["muted"])
        self._m_surface.set_value(snap.active_surface_name, PALETTE["success"] if snap.calibrated else PALETTE["warning"])


class MainWindow(QMainWindow):
    """Primary desktop window routing thread-safe processed frames to active views."""

    _frame_signal = Signal(object)

    NAV_ITEMS: list[tuple[str, AppMode]] = [
        ("Home", AppMode.HOME),
        ("Live Vision", AppMode.LIVE_VISION),
        ("Surface Calibration", AppMode.CALIBRATION),
        ("Virtual Trackpad", AppMode.TRACKPAD),
        ("Virtual Keyboard", AppMode.KEYBOARD),
        ("Drawing Studio", AppMode.DRAWING),
        ("Music Controls", AppMode.MUSIC),
        ("Virtual Instruments", AppMode.INSTRUMENTS),
        ("Gesture Studio", AppMode.GESTURES),
        ("Custom Controls", AppMode.CUSTOM_CONTROLS),
        ("Surface Profiles", AppMode.PROFILES),
        ("Diagnostics", AppMode.DIAGNOSTICS),
        ("Settings", AppMode.SETTINGS),
    ]

    def __init__(self, engine: WallWhisperEngine, show_onboarding: bool = False) -> None:
        super().__init__()
        self.engine = engine
        self.setWindowTitle("WallWhisper — Your surroundings are your interface.")
        self.resize(1320, 840)
        self.setStyleSheet(DARK_QSS)

        central = QWidget()
        self.setCentralWidget(central)
        outer = QHBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Sidebar navigation
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(218)
        sb = QVBoxLayout(sidebar)
        sb.setContentsMargins(12, 16, 12, 14)
        sb.setSpacing(4)

        brand = QLabel("WALLWHISPER")
        brand.setStyleSheet(f"font-size: 16px; font-weight: 800; letter-spacing: 1.5px; color: {PALETTE['primary']}; background: transparent;")
        tagline = QLabel("Your surroundings are your interface.")
        tagline.setStyleSheet(f"font-size: 10px; color: {PALETTE['muted']}; background: transparent;")
        sb.addWidget(brand)
        sb.addWidget(tagline)
        sb.addSpacing(12)

        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)
        self._nav_buttons: dict[AppMode, QPushButton] = {}
        for label, mode in self.NAV_ITEMS:
            btn = QPushButton(label)
            btn.setObjectName("NavButton")
            btn.setCheckable(True)
            btn.clicked.connect(lambda _=False, m=mode: self.navigate(m))
            self._nav_group.addButton(btn)
            self._nav_buttons[mode] = btn
            sb.addWidget(btn)
        sb.addStretch()

        btn_wizard = QPushButton("Setup Wizard")
        btn_wizard.clicked.connect(self._open_onboarding)
        sb.addWidget(btn_wizard)
        outer.addWidget(sidebar)

        # Right area: Header bar + stacked views
        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)

        header = QFrame()
        header.setObjectName("HeaderBar")
        header.setFixedHeight(54)
        hl = QHBoxLayout(header)
        hl.setContentsMargins(18, 0, 18, 0)
        hl.setSpacing(10)

        self._cam_badge = QLabel("CAMERA: INITIALIZING")
        self._cam_badge.setObjectName("Badge")
        self._sys_btn = QPushButton("System Control: OFF (Safe Mode)")
        self._sys_btn.setCheckable(True)
        self._sys_btn.toggled.connect(self._toggle_system_control)
        self._pause_btn = QPushButton("Pause (Esc)")
        self._pause_btn.setObjectName("DangerButton")
        self._pause_btn.clicked.connect(self._toggle_pause)

        hl.addWidget(self._cam_badge)
        hl.addStretch()
        hl.addWidget(self._sys_btn)
        hl.addWidget(self._pause_btn)
        right.addWidget(header)

        self._stack = QStackedWidget()
        self._views: dict[AppMode, QWidget] = {
            AppMode.HOME: _HomeView(engine, self.navigate),
            AppMode.LIVE_VISION: LiveVisionView(engine),
            AppMode.CALIBRATION: CalibrationView(engine),
            AppMode.TRACKPAD: TrackpadView(engine),
            AppMode.KEYBOARD: KeyboardView(engine),
            AppMode.DRAWING: DrawingStudioView(engine),
            AppMode.MUSIC: MusicView(engine),
            AppMode.INSTRUMENTS: InstrumentsView(engine),
            AppMode.GESTURES: GestureStudioView(engine),
            AppMode.CUSTOM_CONTROLS: ControlEditorView(engine),
            AppMode.PROFILES: ProfilesView(engine),
            AppMode.DIAGNOSTICS: DiagnosticsView(engine),
            AppMode.SETTINGS: SettingsView(engine),
        }
        for _, mode in self.NAV_ITEMS:
            self._stack.addWidget(self._views[mode])
        right.addWidget(self._stack, 1)
        outer.addLayout(right, 1)

        # Escape emergency stop shortcut
        esc = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        esc.activated.connect(self._emergency_pause)

        # Thread-safe frame delivery
        self._frame_signal.connect(self._on_frame_ui)
        self.engine.add_frame_callback(self._frame_signal.emit)

        # Periodic status refresh
        self._timer = QTimer(self)
        self._timer.setInterval(350)
        self._timer.timeout.connect(self._refresh_ui)
        self._timer.start()

        self.navigate(AppMode.HOME)

        if show_onboarding:
            QTimer.singleShot(250, self._open_onboarding)

    def navigate(self, mode: AppMode) -> None:
        self.engine.set_app_mode(mode)
        self._stack.setCurrentWidget(self._views[mode])
        btn = self._nav_buttons.get(mode)
        if btn:
            btn.setChecked(True)
        if mode == AppMode.PROFILES:
            self._views[mode].refresh()  # type: ignore[attr-defined]

    def _toggle_system_control(self, checked: bool) -> None:
        self.engine.set_system_control(checked)
        if checked:
            self._sys_btn.setText("System Control: ACTIVE")
            self._sys_btn.setObjectName("DangerButton")
        else:
            self._sys_btn.setText("System Control: OFF (Safe Mode)")
            self._sys_btn.setObjectName("")
        self._sys_btn.style().polish(self._sys_btn)

    def _toggle_pause(self) -> None:
        snap = self.engine.state.snapshot()
        self.engine.set_paused(not snap.paused, reason="User paused")
        self._refresh_ui()

    def _emergency_pause(self) -> None:
        self.engine.emergency.trigger("Escape key pressed")
        self._sys_btn.setChecked(False)
        self._refresh_ui()

    def _open_onboarding(self) -> None:
        dlg = OnboardingDialog(self.engine, self)
        dlg.exec()

    def _on_frame_ui(self, pf: object) -> None:
        if not isinstance(pf, ProcessedFrame):
            return
        mode = self.engine.state.snapshot().app_mode
        if mode == AppMode.HOME:
            home: _HomeView = self._views[AppMode.HOME]  # type: ignore[assignment]
            active = self.engine.calibration.get_active()
            if active:
                home.camera_preview.set_surface_corners(active.corners)
            home.camera_preview.update_frame(pf)
        elif mode == AppMode.LIVE_VISION:
            self._views[AppMode.LIVE_VISION].on_frame(pf)  # type: ignore[attr-defined]
        elif mode == AppMode.CALIBRATION:
            self._views[AppMode.CALIBRATION].on_frame(pf)  # type: ignore[attr-defined]
        elif mode == AppMode.GESTURES:
            self._views[AppMode.GESTURES].on_frame(pf)  # type: ignore[attr-defined]
        elif mode == AppMode.CUSTOM_CONTROLS:
            self._views[AppMode.CUSTOM_CONTROLS].on_frame(pf)  # type: ignore[attr-defined]
        elif mode == AppMode.DRAWING and pf.hands:
            # Mirror live fingertip cursor and draw strokes when touching/pinching
            hid = pf.hands[0].hand_id
            sxy = pf.surface_points.get(hid)
            if sxy:
                from wallwhisper.contact.state_machine import ContactState
                dv: DrawingStudioView = self._views[AppMode.DRAWING]  # type: ignore[assignment]
                state = pf.contact_states.get(hid, ContactState.HOVER)
                is_down = state in (ContactState.TOUCH_DOWN, ContactState.HOLD, ContactState.DRAG)
                if is_down and dv.canvas._active is None:
                    dv.canvas.begin_stroke(sxy[0], sxy[1])
                elif is_down:
                    dv.canvas.move_stroke(sxy[0], sxy[1])
                elif not is_down and dv.canvas._active is not None:
                    dv.canvas.end_stroke()
                else:
                    dv.canvas.move_stroke(sxy[0], sxy[1])

    def _refresh_ui(self) -> None:
        snap = self.engine.state.snapshot()
        if snap.paused:
            self._cam_badge.setText("PAUSED · SAFE")
            self._cam_badge.setStyleSheet(f"color: {PALETTE['error']}; border-color: {PALETTE['error']};")
            self._pause_btn.setText("Resume")
        elif snap.synthetic_mode:
            self._cam_badge.setText("DIAGNOSTIC SYNTHETIC MODE")
            self._cam_badge.setStyleSheet(f"color: {PALETTE['warning']}; border-color: {PALETTE['warning']};")
            self._pause_btn.setText("Pause (Esc)")
        elif snap.camera_active:
            self._cam_badge.setText(f"● LIVE · {snap.camera_name}")
            self._cam_badge.setStyleSheet(f"color: {PALETTE['success']}; border-color: {PALETTE['success']};")
            self._pause_btn.setText("Pause (Esc)")
        else:
            self._cam_badge.setText("CAMERA OFF")
            self._cam_badge.setStyleSheet("")

        mode = snap.app_mode
        view = self._views.get(mode)
        if hasattr(view, "refresh"):
            try:
                view.refresh()  # type: ignore[union-attr]
            except Exception:
                pass

    def closeEvent(self, event: QCloseEvent) -> None:
        self._timer.stop()
        self.engine.stop()
        super().closeEvent(event)
