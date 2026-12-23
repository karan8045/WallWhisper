"""Low-latency polyphonic audio mixer & recorder backed by sounddevice (with safe fallback)."""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from wallwhisper.audio.synthesis import SAMPLE_RATE, write_wav_file

logger = logging.getLogger(__name__)


@dataclass
class _ActiveVoice:
    samples: np.ndarray
    pos: int = 0
    gain: float = 1.0


class AudioEngine:
    """Thread-safe real-time mono mixer with optional continuous XY synth & WAV recording."""

    def __init__(self, sample_rate: int = SAMPLE_RATE, block_size: int = 512) -> None:
        self.sample_rate = sample_rate
        self.block_size = block_size
        self._lock = threading.Lock()
        self._voices: list[_ActiveVoice] = []
        self._synth_active = False
        self._synth_freq = 440.0
        self._synth_mod = 0.5
        self._synth_phase = 0.0
        self._master_gain = 0.75
        self._stream = None
        self._available = False
        self._latency_ms = 0.0
        self._recording = False
        self._recorded_chunks: list[np.ndarray] = []

    @property
    def available(self) -> bool:
        return self._available

    @property
    def latency_ms(self) -> float:
        return self._latency_ms

    @property
    def master_gain(self) -> float:
        return self._master_gain

    @master_gain.setter
    def master_gain(self, value: float) -> None:
        self._master_gain = max(0.0, min(1.0, float(value)))

    def start(self) -> bool:
        if self._stream is not None:
            return self._available
        try:
            import sounddevice as sd  # type: ignore[import-untyped]

            def callback(outdata: np.ndarray, frames: int, _time_info: object, _status: object) -> None:
                block = np.zeros(frames, dtype=np.float32)
                with self._lock:
                    surviving: list[_ActiveVoice] = []
                    for v in self._voices:
                        end = min(len(v.samples), v.pos + frames)
                        n = end - v.pos
                        if n > 0:
                            block[:n] += v.samples[v.pos : end] * v.gain
                            v.pos = end
                        if v.pos < len(v.samples):
                            surviving.append(v)
                    self._voices = surviving

                    if self._synth_active:
                        idx = np.arange(frames, dtype=np.float32)
                        phase = self._synth_phase + 2.0 * np.pi * self._synth_freq * idx / self.sample_rate
                        carrier = np.sin(phase)
                        modulator = np.sin(phase * 2.0) * self._synth_mod * 0.45
                        block += (carrier + modulator) * 0.25
                        self._synth_phase = float((self._synth_phase + 2.0 * np.pi * self._synth_freq * frames / self.sample_rate) % (2.0 * np.pi))

                    block = np.clip(block * self._master_gain, -1.0, 1.0)
                    if self._recording:
                        self._recorded_chunks.append(block.copy())

                outdata[:, 0] = block

            self._stream = sd.OutputStream(
                samplerate=self.sample_rate,
                blocksize=self.block_size,
                channels=1,
                dtype="float32",
                callback=callback,
            )
            self._stream.start()
            self._available = True
            self._latency_ms = float(getattr(self._stream, "latency", 0.0) * 1000.0)
            return True
        except Exception as exc:
            logger.warning("Audio output unavailable: %s", exc)
            self._available = False
            self._stream = None
            return False

    def stop(self) -> None:
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                pass
            self._stream = None
        self._available = False

    def play_buffer(self, samples: np.ndarray, gain: float = 1.0) -> None:
        with self._lock:
            self._voices.append(_ActiveVoice(samples=samples.astype(np.float32), pos=0, gain=gain))

    def set_synth(self, active: bool, freq_hz: float = 440.0, modulation: float = 0.5) -> None:
        with self._lock:
            self._synth_active = active
            self._synth_freq = max(65.0, min(2000.0, float(freq_hz)))
            self._synth_mod = max(0.0, min(1.0, float(modulation)))

    def start_recording(self) -> None:
        with self._lock:
            self._recorded_chunks.clear()
            self._recording = True

    def stop_recording(self) -> np.ndarray:
        with self._lock:
            self._recording = False
            if not self._recorded_chunks:
                return np.zeros(0, dtype=np.float32)
            return np.concatenate(self._recorded_chunks)

    def export_recording(self, destination: Path) -> Path | None:
        samples = self.stop_recording()
        if len(samples) == 0:
            return None
        return write_wav_file(destination, samples, self.sample_rate)
