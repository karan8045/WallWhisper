"""Virtual instrument audio kits (piano, drum pad, XY synth, strings) with loop/metronome."""

from __future__ import annotations

import threading
import time

from wallwhisper.audio.playback import AudioEngine
from wallwhisper.audio.synthesis import (
    note_to_freq,
    synthesize_drum,
    synthesize_key_click,
    synthesize_piano_note,
    synthesize_plucked_string,
)


class InstrumentAudioBank:
    """Caches pre-synthesized low-latency buffers for instant physical playback."""

    def __init__(self, engine: AudioEngine) -> None:
        self.engine = engine
        self._piano_cache: dict[int, object] = {}
        self._drum_cache: dict[str, object] = {
            k: synthesize_drum(k) for k in ("kick", "snare", "hihat", "cymbal", "tom")
        }
        self._string_cache: dict[float, object] = {}
        self._key_click = synthesize_key_click()
        self._metronome_stop = threading.Event()
        self._metronome_thread: threading.Thread | None = None

    def play_piano(self, midi_note: int, gain: float = 0.85) -> None:
        if midi_note not in self._piano_cache:
            self._piano_cache[midi_note] = synthesize_piano_note(midi_note)
        self.engine.play_buffer(self._piano_cache[midi_note], gain=gain)  # type: ignore[arg-type]

    def play_drum(self, pad_name: str, gain: float = 0.9) -> None:
        buf = self._drum_cache.get(pad_name) or self._drum_cache["tom"]
        self.engine.play_buffer(buf, gain=gain)  # type: ignore[arg-type]

    def play_string(self, freq_hz: float, gain: float = 0.8) -> None:
        key = round(freq_hz, 1)
        if key not in self._string_cache:
            self._string_cache[key] = synthesize_plucked_string(key)
        self.engine.play_buffer(self._string_cache[key], gain=gain)  # type: ignore[arg-type]

    def play_key_click(self) -> None:
        self.engine.play_buffer(self._key_click, gain=0.45)

    def set_xy_synth(self, active: bool, norm_x: float, norm_y: float) -> None:
        # Horizontal: pentatonic-like pitch sweep C3..C6; Vertical: modulation depth
        midi = 48.0 + norm_x * 36.0
        freq = note_to_freq(int(round(midi)))
        self.engine.set_synth(active, freq_hz=freq, modulation=1.0 - max(0.0, min(1.0, norm_y)))

    def start_metronome(self, bpm: int = 100) -> None:
        self.stop_metronome()
        self._metronome_stop.clear()
        interval = 60.0 / max(40, min(220, bpm))

        def run() -> None:
            while not self._metronome_stop.is_set():
                self.engine.play_buffer(self._key_click, gain=0.6)
                self._metronome_stop.wait(interval)

        self._metronome_thread = threading.Thread(target=run, name="WallWhisper-Metronome", daemon=True)
        self._metronome_thread.start()

    def stop_metronome(self) -> None:
        self._metronome_stop.set()
        if self._metronome_thread and self._metronome_thread.is_alive():
            self._metronome_thread.join(timeout=0.5)
        self._metronome_thread = None
