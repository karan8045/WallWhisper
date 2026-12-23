"""Gesture Studio for inspecting built-in gestures and recording/training custom gestures."""

from __future__ import annotations

import json
import time

from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from wallwhisper.core.application import ProcessedFrame, WallWhisperEngine
from wallwhisper.gestures.custom_gestures import CustomGestureDefinition
from wallwhisper.ui.components.widgets import Card, section_header
from wallwhisper.vision.landmark_features import normalize_pose_vector


class GestureStudioView(QWidget):
    def __init__(self, engine: WallWhisperEngine, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.engine = engine
        self._defs: list[CustomGestureDefinition] = []
        self._draft_samples: list[list[float]] = []
        self._last_landmarks: list[tuple[float, float, float]] | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)
        root.addWidget(section_header("Gesture Studio", "Built-in static & dynamic gestures plus custom demonstration recording and local training."))

        body = QHBoxLayout()
        builtin = Card()
        bl = QVBoxLayout(builtin)
        bl.addWidget(QLabel("Built-in Gestures"))
        lst = QListWidget()
        lst.addItems([
            "Open Palm (static)", "Closed Fist (static)", "Index Pointing (static)",
            "Thumb Up (static)", "Thumb Down (static)", "Pinch (static)",
            "Two Fingers (static)", "Three Fingers (static)",
            "Swipe Left (dynamic)", "Swipe Right (dynamic)", "Swipe Up (dynamic)",
            "Swipe Down (dynamic)", "Circle (dynamic)", "Two-Finger Rotation (dynamic)",
        ])
        bl.addWidget(lst)
        body.addWidget(builtin, 1)

        custom = Card()
        cl = QVBoxLayout(custom)
        cl.addWidget(QLabel("Create Custom Static Pose"))
        self._name = QLineEdit("Custom Wave")
        self._action_combo = QComboBox()
        for act in engine.actions.list_actions():
            self._action_combo.addItem(f"{act.label} ({act.action_id})", act.action_id)
        self._status = QLabel("Capture 3+ demonstrations from the live hand feed.")
        self._status.setWordWrap(True)
        self._status.setObjectName("Muted")
        btn_capture = QPushButton("Capture Current Hand Pose")
        btn_train = QPushButton("Save & Train Custom Gesture")
        btn_train.setObjectName("PrimaryButton")
        btn_capture.clicked.connect(self._capture)
        btn_train.clicked.connect(self._save_and_train)
        self._custom_list = QListWidget()

        cl.addWidget(QLabel("Gesture Name"))
        cl.addWidget(self._name)
        cl.addWidget(QLabel("Assigned Action"))
        cl.addWidget(self._action_combo)
        cl.addWidget(btn_capture)
        cl.addWidget(btn_train)
        cl.addWidget(self._status)
        cl.addWidget(self._custom_list)
        body.addWidget(custom, 1)
        root.addLayout(body, 1)

    def on_frame(self, pf: ProcessedFrame) -> None:
        if pf.hands:
            self._last_landmarks = pf.hands[0].filtered_landmarks

    def _capture(self) -> None:
        if self._last_landmarks is None:
            self._status.setText("No live hand detected — hold your hand in view first.")
            return
        self._draft_samples.append(normalize_pose_vector(self._last_landmarks))
        self._status.setText(f"Captured {len(self._draft_samples)} sample(s).")

    def _save_and_train(self) -> None:
        name = self._name.text().strip()
        if not name or not self._draft_samples:
            self._status.setText("Provide a name and capture at least 1 sample.")
            return
        action_id = str(self._action_combo.currentData())
        g = CustomGestureDefinition(name=name, kind="static", action_id=action_id, samples=list(self._draft_samples))
        self._defs.append(g)
        self._draft_samples.clear()
        res = self.engine.gestures.train_custom(self._defs)
        self.engine.db.save_entity(
            "gesture_definitions",
            g.gesture_id,
            {
                "name": g.name,
                "kind": g.kind,
                "action_json": json.dumps({"action_id": g.action_id}),
                "samples_json": json.dumps(g.samples),
                "enabled": 1,
                "updated_at": time.time(),
            },
        )
        self._custom_list.addItem(f"{g.name} → {g.action_id} ({len(g.samples)} samples)")
        self._status.setText(f"Trained {res.gesture_count} custom gesture(s). Accuracy estimate: {res.leave_one_out_accuracy:.0%}.")
