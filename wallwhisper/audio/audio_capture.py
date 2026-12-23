"""Optional microphone acoustic transient detector (never stores recordings)."""

from __future__ import annotations

import logging
import math
import threading
import time

import numpy as np

logger = logging.getLogger(__name__)


class AudioTapCapture:
    """Monitors short audio blocks to emit acoustic tap impulse timestamps.

    Strictly requires explicit user opt-in and never records or writes audio to disk.
    """

    def __init__(self, sample_rate: int = 16000, block_size: int = 256, threshold_db: float = 12.0) -> None:
        self.sample_rate = sample_rate
        self.block_size = block_size
        self.threshold_db = threshold_db
        self._stream = None
        self._running = False
        self._lock = threading.Lock()
        self._noise_floor = 0.008
        self._last_impulse_ts: float | None = None
        self._last_impulse_db: float = 0.0
        self._cooldown_s = 0.12

    @property
    def running(self) -> bool:
        return self._running

    @property
    def last_impulse_ts(self) -> float | None:
        with self._lock:
            return self._last_impulse_ts

    def get_recent_impulse(self, now: float, max_age_s: float = 0.25) -> float | None:
        with self._lock:
            if self._last_impulse_ts is not None and (now - self._last_impulse_ts) <= max_age_s:
                return self._last_impulse_ts
            return None

    def start(self) -> bool:
        if self._running:
            return True
        try:
            import sounddevice as sd  # type: ignore[import-untyped]

            def callback(indata: np.ndarray, _frames: int, _time_info: object, _status: object) -> None:
                mono = indata[:, 0]
                rms = float(np.sqrt(np.mean(mono * mono)))
                now = time.monotonic()
                with self._lock:
                    floor = max(1e-5, self._noise_floor)
                    snr_db = 20.0 * math.log10(max(rms, 1e-6) / floor)
                    if snr_db >= self.threshold_db:
                        last = self._last_impulse_ts or -10.0
                        if now - last >= self._cooldown_s:
                            self._last_impulse_ts = now
                            self._last_impulse_db = snr_db
                    else:
                        # Slow adaptive ambient noise floor tracking
                        self._noise_floor = 0.96 * self._noise_floor + 0.04 * max(rms, 1e-4)

            self._stream = sd.InputStream(
                samplerate=self.sample_rate,
                blocksize=self.block_size,
                channels=1,
                dtype="float32",
                callback=callback,
            )
            self._stream.start()
            self._running = True
            return True
        except Exception as exc:
            logger.warning("Microphone input unavailable or permission denied: %s", exc)
            self._running = False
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
        self._running = False
