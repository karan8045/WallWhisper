"""Virtual Musical Instruments view (Piano, Drum Pad, XY Synth, Strings) with WAV recording."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QMouseEvent, QPainter, QPen
from PySide6.QtWidgets import QComboBox, QFileDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from wallwhisper.core.application import WallWhisperEngine
from wallwhisper.ui.components.widgets import Card, section_header
from wallwhisper.ui.themes.dark import PALETTE


class _InstrumentPadWidget(QWidget):
    def __init__(self, engine: WallWhisperEngine) -> None:
        super().__init__()
        self.engine = engine
        self.setMinimumHeight(290)
        self._pressed = False

    def _norm(self, event: QMouseEvent) -> tuple[float, float]:
        return (
            max(0.0, min(1.0, event.position().x() / max(1, self.width()))),
            max(0.0, min(1.0, event.position().y() / max(1, self.height()))),
        )

    def mousePressEvent(self, event: QMouseEvent) -> None:
        self._pressed = True
        self.engine.instruments.trigger_down(*self._norm(event))
        self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._pressed:
            self.engine.instruments.trigger_move(*self._norm(event), True)
            self.update()

    def mouseReleaseEvent(self, _event: QMouseEvent) -> None:
        self._pressed = False
        self.engine.instruments.trigger_up()
        self.update()

    def paintEvent(self, _e: object) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(PALETTE["bg"]))
        w, h = self.width(), self.height()
        inst = self.engine.instruments.active_instrument

        if inst == "piano":
            for k in self.engine.instruments.piano_keys():
                r = QRectF(k.x * w, k.y * h, k.w * w, k.h * h)
                active = k.label == self.engine.instruments.last_triggered
                p.setBrush(QColor(PALETTE["primary"]) if active else QColor("#E2E8F0"))
                p.setPen(QPen(QColor(PALETTE["bg"]), 2.0))
                p.drawRoundedRect(r, 8, 8)
                p.setPen(QColor("#0F172A"))
                p.setFont(QFont("Inter", 13, QFont.Weight.Bold))
                p.drawText(r, Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignHCenter, k.label + "\n")
        elif inst == "drums":
            colors = [PALETTE["primary"], PALETTE["secondary"], PALETTE["success"], PALETTE["warning"]]
            for pad, col in zip(self.engine.instruments.DRUM_PADS, colors):
                r = QRectF(pad.x * w, pad.y * h, pad.w * w, pad.h * h)
                c = QColor(col)
                p.setBrush(QColor(c.red(), c.green(), c.blue(), 65))
                p.setPen(QPen(c, 2.0))
                p.drawRoundedRect(r, 14, 14)
                p.setPen(QColor(PALETTE["text"]))
                p.setFont(QFont("Inter", 14, QFont.Weight.Bold))
                p.drawText(r, Qt.AlignmentFlag.AlignCenter, pad.label)
        elif inst == "xy_synth":
            p.setPen(QPen(QColor(PALETTE["primary"]), 1.5))
            p.setBrush(QColor(110, 231, 249, 20))
            p.drawRoundedRect(20, 20, w - 40, h - 40, 14, 14)
            p.setPen(QColor(PALETTE["muted"]))
            p.setFont(QFont("Inter", 12))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Drag or Touch Anywhere\nX → Pitch   |   Y → Modulation")
        else:
            freqs = self.engine.instruments.STRING_FREQS
            for idx, f in enumerate(freqs):
                y = (idx + 0.5) / len(freqs) * h
                p.setPen(QPen(QColor(PALETTE["primary"]), 1.5 + (len(freqs) - idx) * 0.45))
                p.drawLine(24, int(y), w - 24, int(y))
                p.setPen(QColor(PALETTE["muted"]))
                p.drawText(28, int(y) - 6, f"{f:.0f} Hz")
        p.end()


class InstrumentsView(QWidget):
    def __init__(self, engine: WallWhisperEngine, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.engine = engine
        self._recording = False
        self._metronome = False

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)
        root.addWidget(section_header("Virtual Instruments", "Play Piano, Drum Pads, XY Synthesizer, or Plucked Strings from your desk or wall. Low-latency local NumPy synthesis."))

        bar = QHBoxLayout()
        self._inst_combo = QComboBox()
        self._inst_combo.addItems(["piano", "drums", "xy_synth", "strings"])
        self._inst_combo.currentTextChanged.connect(self._set_inst)
        self._btn_rec = QPushButton("Start Recording")
        self._btn_rec.clicked.connect(self._toggle_rec)
        self._btn_metro = QPushButton("Metronome")
        self._btn_metro.clicked.connect(self._toggle_metro)
        self._latency = QLabel(f"Audio Output: {'Active' if engine.audio.available else 'Silent fallback'} ({engine.audio.latency_ms:.1f} ms)")
        self._latency.setObjectName("Muted")
        bar.addWidget(QLabel("Instrument:"))
        bar.addWidget(self._inst_combo)
        bar.addWidget(self._btn_rec)
        bar.addWidget(self._btn_metro)
        bar.addStretch()
        bar.addWidget(self._latency)
        root.addLayout(bar)

        card = Card()
        cl = QVBoxLayout(card)
        self._pad = _InstrumentPadWidget(engine)
        cl.addWidget(self._pad)
        root.addWidget(card, 1)

    def _set_inst(self, name: str) -> None:
        self.engine.instruments.active_instrument = name
        self.engine.instruments.trigger_up()
        self._pad.update()

    def _toggle_rec(self) -> None:
        if not self._recording:
            self.engine.audio.start_recording()
            self._recording = True
            self._btn_rec.setText("Stop & Export WAV")
            self._btn_rec.setObjectName("DangerButton")
        else:
            self._recording = False
            self._btn_rec.setText("Start Recording")
            self._btn_rec.setObjectName("")
            path, _ = QFileDialog.getSaveFileName(self, "Export WAV", "wallwhisper_session.wav", "WAV Audio (*.wav)")
            if path:
                self.engine.audio.export_recording(Path(path))
            else:
                self.engine.audio.stop_recording()
        self._btn_rec.style().polish(self._btn_rec)

    def _toggle_metro(self) -> None:
        self._metronome = not self._metronome
        if self._metronome:
            self.engine.instrument_bank.start_metronome(100)
            self._btn_metro.setText("Stop Metronome")
        else:
            self.engine.instrument_bank.stop_metronome()
            self._btn_metro.setText("Metronome")
