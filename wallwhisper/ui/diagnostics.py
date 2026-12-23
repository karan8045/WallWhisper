"""Diagnostics & Contact Accuracy Evaluation view with honest real-time telemetry."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from wallwhisper.core.application import WallWhisperEngine
from wallwhisper.diagnostics.accuracy import EvaluationTrial
from wallwhisper.diagnostics.reports import export_diagnostic_report
from wallwhisper.ui.components.widgets import Card, MetricTile, section_header
from wallwhisper.ui.themes.dark import PALETTE


class DiagnosticsView(QWidget):
    def __init__(self, engine: WallWhisperEngine, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.engine = engine

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)
        root.addWidget(section_header("Diagnostics & Accuracy", "Real software telemetry (never fabricated) and ground-truth contact accuracy evaluation."))

        grid = QGridLayout()
        grid.setSpacing(10)
        self._cam_fps = MetricTile("Camera FPS", "0.0")
        self._inf_fps = MetricTile("Inference FPS", "0.0")
        self._latency = MetricTile("Software Latency", "0.0 ms", PALETTE["secondary"])
        self._drops = MetricTile("Dropped Frames", "0", PALETTE["warning"])
        self._cpu = MetricTile("CPU Usage", "0.0%")
        self._mem = MetricTile("Memory (RSS)", "0 MB")
        self._hand_c = MetricTile("Hand Confidence", "0%", PALETTE["success"])
        self._contact_c = MetricTile("Contact Confidence", "0%", PALETTE["success"])
        tiles = [self._cam_fps, self._inf_fps, self._latency, self._drops, self._cpu, self._mem, self._hand_c, self._contact_c]
        for idx, tile in enumerate(tiles):
            grid.addWidget(tile, idx // 4, idx % 4)
        root.addLayout(grid)

        note = QLabel("Note: Software Latency measures frame processing time only — not full physical camera-to-display latency.")
        note.setObjectName("Muted")
        root.addWidget(note)

        eval_card = Card()
        el = QVBoxLayout(eval_card)
        el.addWidget(QLabel("Contact Accuracy Evaluation (Labeled Ground-Truth Trials)"))
        self._eval_summary = QLabel("No evaluation trials recorded yet. Record labeled touch vs hover outcomes below.")
        self._eval_summary.setWordWrap(True)
        self._eval_summary.setObjectName("Muted")
        el.addWidget(self._eval_summary)

        btns = QHBoxLayout()
        for text, gt, pred in [
            ("Log TP (Touch Detected)", True, True),
            ("Log FN (Missed Touch)", True, False),
            ("Log FP (False Activation)", False, True),
            ("Log TN (Hover Ignored)", False, False),
        ]:
            b = QPushButton(text)
            b.clicked.connect(lambda _=False, g=gt, p=pred: self._log_trial(g, p))
            btns.addWidget(b)
        btn_reset = QPushButton("Reset Trials")
        btn_reset.clicked.connect(self._reset_trials)
        btns.addWidget(btn_reset)
        el.addLayout(btns)
        root.addWidget(eval_card)

        export_row = QHBoxLayout()
        btn_export = QPushButton("Export Sanitized Diagnostic Report (JSON)")
        btn_export.setObjectName("PrimaryButton")
        btn_export.clicked.connect(self._export_report)
        self._export_status = QLabel("")
        self._export_status.setObjectName("Muted")
        export_row.addWidget(btn_export)
        export_row.addWidget(self._export_status)
        export_row.addStretch()
        root.addLayout(export_row)
        root.addStretch()

    def _log_trial(self, gt: bool, pred: bool) -> None:
        mode = self.engine.config.contact.interaction_mode.value
        self.engine.accuracy.add_trial(
            EvaluationTrial(
                trial_type="touch" if gt else "hover",
                ground_truth_touch=gt,
                predicted_touch=pred,
                mode=mode,
            )
        )
        s = self.engine.accuracy.summarize(mode)
        self._eval_summary.setText(
            f"Mode: {s.mode} | Trials: {s.total_trials} | TP={s.tp} FP={s.fp} TN={s.tn} FN={s.fn}\n"
            f"Precision: {s.precision:.1%}  ·  Recall: {s.recall:.1%}  ·  F1: {s.f1:.1%}\n"
            f"{s.recommendation_note()}"
        )

    def _reset_trials(self) -> None:
        self.engine.accuracy.clear()
        self._eval_summary.setText("Evaluation trials cleared.")

    def _export_report(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export Diagnostic Report", "wallwhisper_diagnostics.json", "JSON (*.json)")
        if not path:
            return
        snap = self.engine.perf.snapshot(self.engine.capture.measured_fps, self.engine.frame_buffer.dropped_frames)
        acc = self.engine.accuracy.summarize() if self.engine.accuracy.trials else None
        export_diagnostic_report(Path(path), snap, self.engine.capabilities, acc)
        self._export_status.setText(f"Exported to {Path(path).name} (no frames or audio included).")

    def refresh(self) -> None:
        snap = self.engine.perf.snapshot(self.engine.capture.measured_fps, self.engine.frame_buffer.dropped_frames)
        self._cam_fps.set_value(f"{snap.camera_fps:.1f}")
        self._inf_fps.set_value(f"{snap.inference_fps:.1f}")
        self._latency.set_value(f"{snap.processing_latency_ms:.1f} ms", PALETTE["secondary"])
        self._drops.set_value(str(snap.dropped_frames), PALETTE["warning"])
        self._cpu.set_value(f"{snap.cpu_percent:.0f}%")
        self._mem.set_value(f"{snap.memory_mb:.0f} MB")
        self._hand_c.set_value(f"{snap.hand_confidence:.0%}", PALETTE["success"])
        self._contact_c.set_value(f"{snap.contact_confidence:.0%}", PALETTE["success"])
