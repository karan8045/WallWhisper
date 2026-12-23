"""Real-time NumPy sound synthesis for piano, drums, XY synth, and plucked strings."""

from __future__ import annotations

import io
import math
import wave
from pathlib import Path

import numpy as np

SAMPLE_RATE = 44100


def note_to_freq(midi_note: int) -> float:
    return 440.0 * (2.0 ** ((midi_note - 69) / 12.0))


def synthesize_piano_note(midi_note: int, duration_s: float = 0.9, sample_rate: int = SAMPLE_RATE) -> np.ndarray:
    freq = note_to_freq(midi_note)
    t = np.linspace(0.0, duration_s, int(sample_rate * duration_s), endpoint=False, dtype=np.float32)
    env = np.exp(-t * 3.8) * (1.0 - np.exp(-t * 160.0))
    wave_sig = (
        0.60 * np.sin(2.0 * np.pi * freq * t)
        + 0.25 * np.sin(2.0 * np.pi * 2.0 * freq * t) * np.exp(-t * 2.0)
        + 0.12 * np.sin(2.0 * np.pi * 3.0 * freq * t) * np.exp(-t * 3.5)
        + 0.05 * np.sin(2.0 * np.pi * 4.0 * freq * t) * np.exp(-t * 5.0)
    )
    return (wave_sig * env * 0.5).astype(np.float32)


def synthesize_drum(kind: str, sample_rate: int = SAMPLE_RATE) -> np.ndarray:
    rng = np.random.default_rng(42)
    if kind == "kick":
        d = 0.32
        t = np.linspace(0.0, d, int(sample_rate * d), endpoint=False, dtype=np.float32)
        freq = 140.0 * np.exp(-t * 18.0) + 42.0
        phase = 2.0 * np.pi * np.cumsum(freq) / sample_rate
        return (np.sin(phase) * np.exp(-t * 10.0) * 0.85).astype(np.float32)
    if kind == "snare":
        d = 0.22
        t = np.linspace(0.0, d, int(sample_rate * d), endpoint=False, dtype=np.float32)
        noise = rng.uniform(-1.0, 1.0, size=t.shape).astype(np.float32)
        body = np.sin(2.0 * np.pi * 190.0 * t) * np.exp(-t * 22.0)
        return ((noise * np.exp(-t * 16.0) * 0.55) + (body * 0.45)).astype(np.float32)
    if kind == "hihat":
        d = 0.09
        t = np.linspace(0.0, d, int(sample_rate * d), endpoint=False, dtype=np.float32)
        noise = rng.uniform(-1.0, 1.0, size=t.shape).astype(np.float32)
        hp = np.diff(noise, prepend=0.0)
        return (hp * np.exp(-t * 42.0) * 0.45).astype(np.float32)
    if kind == "cymbal":
        d = 0.75
        t = np.linspace(0.0, d, int(sample_rate * d), endpoint=False, dtype=np.float32)
        noise = rng.uniform(-1.0, 1.0, size=t.shape).astype(np.float32)
        hp = np.diff(noise, prepend=0.0)
        return (hp * np.exp(-t * 4.5) * 0.35).astype(np.float32)
    # generic click/perc
    d = 0.14
    t = np.linspace(0.0, d, int(sample_rate * d), endpoint=False, dtype=np.float32)
    return (np.sin(2.0 * np.pi * 320.0 * t) * np.exp(-t * 24.0) * 0.5).astype(np.float32)


def synthesize_plucked_string(freq: float, duration_s: float = 1.2, sample_rate: int = SAMPLE_RATE) -> np.ndarray:
    """Karplus-Strong plucked string synthesis."""
    n_samples = int(sample_rate * duration_s)
    period = max(2, int(round(sample_rate / max(freq, 40.0))))
    rng = np.random.default_rng(int(freq * 10) % 10000)
    buf = rng.uniform(-1.0, 1.0, size=period).astype(np.float32)
    out = np.zeros(n_samples, dtype=np.float32)
    idx = 0
    for i in range(n_samples):
        out[i] = buf[idx]
        nxt = (idx + 1) % period
        buf[idx] = 0.498 * (buf[idx] + buf[nxt])
        idx = nxt
    return (out * 0.55).astype(np.float32)


def synthesize_key_click(sample_rate: int = SAMPLE_RATE) -> np.ndarray:
    d = 0.03
    t = np.linspace(0.0, d, int(sample_rate * d), endpoint=False, dtype=np.float32)
    sig = np.sin(2.0 * np.pi * 1100.0 * t) * np.exp(-t * 150.0)
    return (sig * 0.25).astype(np.float32)


def synthesize_test_tone_loop(duration_s: float = 4.0, sample_rate: int = SAMPLE_RATE) -> np.ndarray:
    """Gentle ambient chord progression for the internal Music Controller test player."""
    chords = [(261.63, 329.63, 392.00), (220.00, 261.63, 329.63), (174.61, 220.00, 261.63), (196.00, 246.94, 293.66)]
    seg = duration_s / len(chords)
    parts: list[np.ndarray] = []
    for chord in chords:
        t = np.linspace(0.0, seg, int(sample_rate * seg), endpoint=False, dtype=np.float32)
        env = np.sin(np.pi * t / seg) ** 0.5
        s = sum(np.sin(2.0 * np.pi * f * t) for f in chord) / len(chord)
        parts.append((s * env * 0.28).astype(np.float32))
    return np.concatenate(parts)


def write_wav_file(path: Path, samples: np.ndarray, sample_rate: int = SAMPLE_RATE) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(samples, -1.0, 1.0)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())
    return path
