# WallWhisper

> **"Your surroundings are your interface."**

**WallWhisper** is a real-time, 100% local-first computer vision desktop application that transforms ordinary physical surfaces — tables, walls, notebooks, desks, and floors — into interactive input devices using a standard RGB webcam.

Built with **Python 3.11+**, **OpenCV**, **MediaPipe Hand Landmarker**, **NumPy / SciPy / Scikit-learn**, **PySide6**, **pynput**, **sounddevice**, and **SQLite**.

---

## Key Features

- **Real-Time Hand & Fingertip Tracking** — MediaPipe Hand Landmarker (up to 2 hands), persistent hand identity tracking across crossings, raw & filtered streams, and adaptive smoothing (**One Euro Filter**, EMA, Kalman).
- **Multi-Surface Calibration & Homography** — 4-corner perspective calibration (mouse click, fingertip dwell, auto-rectangle detection, or printable ArUco markers) with convexity/area/conditioning validation and multi-monitor/DPI coordinate mapping.
- **Honest Multi-Modal Contact Detection** — No single RGB camera guarantees perfect contact detection from every angle. WallWhisper ships with multiple modes:
  - **Pinch-to-Click** *(Recommended reliable default)*
  - **Hover / Dwell Activation**
  - **Monocular Contact Fusion** *(motion tap kinematics + calibrated relative depth + finger posture + optional shadow cues + personalized scikit-learn classifier)*
  - **Audio-Assisted Tap Detection** *(optional local mic impulse sync — never recorded)*
  - Extensible `DepthProvider` interface for stereo / RGB-D hardware
- **10-State Contact State Machine** — Hysteresis, debouncing, double-tap, long-press, drag, cooldown, and safe tracking-loss release.
- **13-View Dark Translucent Desktop Workspace**:
  - **Home**, **Live Vision**, **Surface Calibration**, **Virtual Trackpad** *(Absolute & Relative)*, **Virtual Keyboard** *(QWERTY, Compact, Numpad, Calculator, Shortcuts + safe internal editor)*, **Drawing Studio** *(layers, brushes, shape assist, PNG/SVG/JSON export)*, **Music Controls**, **Virtual Instruments** *(Piano, Drum Pad, XY Synth, Plucked Strings + WAV recorder & metronome)*, **Gesture Studio** *(14 built-in + custom static/DTW gesture trainer)*, **Custom Controls & Paper Mode** *(hand-drawn paper interface detector)*, **Surface Profiles** *(versioned JSON import/export)*, **Diagnostics & Accuracy Evaluation** *(Precision, Recall, F1, confusion matrix)*, and **Settings & Privacy**.
- **Privacy & Safety First**:
  - Zero cloud inference, zero accounts, zero telemetry, zero camera/audio recording by default.
  - Starts in **App-Only Safe Mode** (`System Control: OFF`).
  - `Escape` key and global hotkey emergency stop immediately pause interaction and release held OS buttons/keys.
  - Safe JSON-only profile import/export with an allowlisted `ActionRegistry` (no arbitrary code execution or untrusted `pickle`).

---

## Quick Start

### 1. Automated Setup (macOS / Linux)
```bash
chmod +x scripts/install.sh
./scripts/install.sh
```

### 2. Manual Setup
```bash
python3.11 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python scripts/download_model.py
```

### 3. Launch WallWhisper
```bash
# Normal live webcam launch
python -m wallwhisper.main

# Explicitly labeled synthetic diagnostic mode (no webcam required)
python -m wallwhisper.main --synthetic
```

### 4. Run Automated Tests
```bash
pytest
```

---

## Project Architecture

```text
wallwhisper/
├── core/           # Orchestrator, typed config, EventBus, StateManager, permissions
├── camera/         # Threaded OpenCV capture, single-slot LatestFrameBuffer, enumeration
├── vision/         # MediaPipe wrapper, smoothing, identity, Paper Mode, ArUco markers
├── calibration/    # Quad validation, homography, coordinate mapping, intrinsics, drift
├── contact/        # Motion, depth, posture, shadow, audio, ML classifier, fusion, FSM
├── gestures/       # 14 built-in gestures + custom static/DTW trainer & recognizer
├── interactions/   # Trackpad, Keyboard, Drawing, Music, Instruments, Controls, Slides
├── automation/     # Safe mouse/keyboard/media adapters, ActionRegistry, EmergencyStop
├── audio/          # NumPy synthesis (piano, drums, synth, strings), mixer, mic tap
├── storage/        # SQLite w/ migrations, validated JSON profiles, safe model storage
├── diagnostics/    # Live software telemetry, accuracy evaluation, sanitized JSON report
└── ui/             # PySide6 dark translucent workspace + 5-step onboarding wizard
```

See detailed documentation in [`docs/`](docs/):
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)
- [`docs/CALIBRATION.md`](docs/CALIBRATION.md)
- [`docs/CONTACT_DETECTION.md`](docs/CONTACT_DETECTION.md)
- [`docs/TROUBLESHOOTING.md`](docs/TROUBLESHOOTING.md)
- [`docs/PRIVACY.md`](docs/PRIVACY.md)

---

## Model Licensing
WallWhisper downloads Google's official MediaPipe `hand_landmarker.task` model (Apache 2.0 license) locally via `scripts/download_model.py` so the repository stays lightweight while remaining 100% offline-capable after setup.

## Known Limitations
- **Monocular Depth Ambiguity**: Absolute millimeter distance from fingertip to surface cannot be measured reliably from a single RGB webcam alone. Side-oblique camera angles (35°–55°), personalized calibration samples, and optional audio tap fusion improve estimates; Pinch-to-Click and Dwell remain the most dependable fallback modes.
- **Physical Display Feedback**: An ordinary wall cannot display graphics directly without a projector or companion screen. Use the Live Vision overlay, on-screen Drawing Studio, or companion monitor.
- **Hardware Verification**: Automated tests cover geometry, state machines, classifiers, storage, audio synthesis, and UI smoke checks using synthetic fixtures. See [`tests/hardware/CHECKLIST.md`](tests/hardware/CHECKLIST.md) for real-webcam evaluation.

## License
MIT License — see [`LICENSE`](LICENSE).
