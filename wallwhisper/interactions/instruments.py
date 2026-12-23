"""Virtual musical instruments: Piano, Drum Pad, XY Synthesizer, and String Instrument."""

from __future__ import annotations

from dataclasses import dataclass

from wallwhisper.audio.instruments import InstrumentAudioBank


@dataclass
class PadRegion:
    label: str
    value: str
    x: float
    y: float
    w: float
    h: float


class VirtualInstrumentsEngine:
    """Spatial hit-testing and audio trigger routing for four playable instruments."""

    PIANO_LABELS = ["C", "D", "E", "F", "G", "A", "B", "C5"]
    PIANO_OFFSETS = [0, 2, 4, 5, 7, 9, 11, 12]
    DRUM_PADS = [
        PadRegion("KICK", "kick", 0.04, 0.12, 0.44, 0.36),
        PadRegion("SNARE", "snare", 0.52, 0.12, 0.44, 0.36),
        PadRegion("HI-HAT", "hihat", 0.04, 0.54, 0.44, 0.36),
        PadRegion("CYMBAL", "cymbal", 0.52, 0.54, 0.44, 0.36),
    ]
    STRING_FREQS = [196.0, 246.94, 293.66, 329.63, 392.0, 440.0]

    def __init__(self, bank: InstrumentAudioBank) -> None:
        self.bank = bank
        self.active_instrument = "piano"  # piano | drums | xy_synth | strings
        self.octave = 4
        self.sustain = True
        self.last_triggered: str | None = None
        self._last_string_idx: int | None = None

    def piano_keys(self) -> list[PadRegion]:
        n = len(self.PIANO_LABELS)
        w = 0.92 / n
        base_midi = (self.octave + 1) * 12
        return [
            PadRegion(label=lbl, value=str(base_midi + off), x=0.04 + i * w, y=0.14, w=w - 0.008, h=0.72)
            for i, (lbl, off) in enumerate(zip(self.PIANO_LABELS, self.PIANO_OFFSETS))
        ]

    def trigger_down(self, norm_x: float, norm_y: float) -> str | None:
        if self.active_instrument == "piano":
            for k in self.piano_keys():
                if k.x <= norm_x <= k.x + k.w and k.y <= norm_y <= k.y + k.h:
                    self.bank.play_piano(int(k.value))
                    self.last_triggered = k.label
                    return k.label
        elif self.active_instrument == "drums":
            for p in self.DRUM_PADS:
                if p.x <= norm_x <= p.x + p.w and p.y <= norm_y <= p.y + p.h:
                    self.bank.play_drum(p.value)
                    self.last_triggered = p.label
                    return p.label
        elif self.active_instrument == "xy_synth":
            self.bank.set_xy_synth(True, norm_x, norm_y)
            self.last_triggered = f"Synth ({norm_x:.2f}, {norm_y:.2f})"
            return self.last_triggered
        elif self.active_instrument == "strings":
            idx = max(0, min(len(self.STRING_FREQS) - 1, int(norm_y * len(self.STRING_FREQS))))
            freq = self.STRING_FREQS[idx]
            self.bank.play_string(freq)
            self.last_triggered = f"String {idx + 1} ({freq:.0f} Hz)"
            self._last_string_idx = idx
            return self.last_triggered
        return None

    def trigger_move(self, norm_x: float, norm_y: float, is_pressed: bool) -> None:
        if self.active_instrument == "xy_synth" and is_pressed:
            self.bank.set_xy_synth(True, norm_x, norm_y)
        elif self.active_instrument == "strings":
            idx = max(0, min(len(self.STRING_FREQS) - 1, int(norm_y * len(self.STRING_FREQS))))
            if idx != self._last_string_idx:
                self._last_string_idx = idx
                self.bank.play_string(self.STRING_FREQS[idx])
                self.last_triggered = f"String {idx + 1}"

    def trigger_up(self) -> None:
        if self.active_instrument == "xy_synth":
            self.bank.set_xy_synth(False, 0.5, 0.5)
        self._last_string_idx = None
