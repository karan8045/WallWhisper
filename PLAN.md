# WallWhisper — Engineering Plan

> "Your surroundings are your interface."

## Objective
Build a complete, local-first, real-time computer vision desktop application that transforms ordinary physical surfaces (tables, walls, notebooks, floors, custom planes) into interactive input devices using a standard RGB webcam.

## Core Design Principles
1. **Honesty about Monocular Physics**: A single RGB webcam cannot directly measure absolute millimeter fingertip-to-surface distance. WallWhisper implements multiple complementary interaction modes (Monocular Contact Estimation, Pinch-to-Click, Dwell/Hover Activation, Audio-Assisted Tap Detection, plus extensible Stereo & Depth interfaces) and reports real confidence and measured evaluation metrics—never claiming perfect detection or fabricating accuracy.
2. **Real-Time Latest-Frame Pipeline**: Non-blocking capture thread → latest-frame buffer (zero queue buildup) → preprocessing → MediaPipe Hand Landmarker → persistent identity tracking → adaptive smoothing (One Euro / EMA / Kalman) → homography projection → contact fusion & state machine → centralized event bus → interaction modules & PySide6 UI.
3. **Local-First Privacy & Safety**: Zero cloud APIs, zero telemetry, zero camera recording by default, no keylogging, explicit consent for system-wide automation, application-only test mode at startup, Escape / global emergency stop hotkey, automatic mouse-button release on pause or tracking loss.
4. **Clean Separation of Concerns**: Mathematical, geometric, state-machine, gesture, and storage engines are completely decoupled from Qt widgets and hardware capture so they can be rigorously unit- and integration-tested with synthetic fixtures and verified separately on live webcam hardware.

## Phased Roadmap

### Phase 1 — Functional Computer Vision MVP
- Core app infrastructure (config, event bus, state manager, permissions).
- Threaded webcam capture, device enumeration, resolution switching, horizontal mirroring, latest-frame buffer, graceful shutdown.
- MediaPipe Hand Landmarker integration (up to 2 hands) with persistent ID tracking and One Euro / EMA / Kalman smoothing.
- Four-corner surface calibration with geometry validation (convexity, ordering, area, self-intersection, perspective distortion), optional ArUco detection, and homography mapping to normalized/canvas/screen coordinates.
- Pinch-to-click, dwell/hover activation, motion-based tap detection, and contact state machine with hysteresis and debouncing.
- Interactive drawing canvas, virtual button triggering, emergency pause, and SQLite/JSON persistence.

### Phase 2 — Physical Contact Intelligence
- Calibrated relative depth estimator using hand-normalized features and spatial surface calibration samples.
- Finger posture detector (joint angles, tip orientation, extension, palm geometry).
- Optional shadow / local visual surface cue detector with automatic reliability gating.
- Optional audio-assisted tap detection using `sounddevice` transient detection synchronized with fingertip motion (no recordings saved).
- Personalized local scikit-learn classifier (Logistic Regression, Random Forest, Gradient Boosting) trained with session-level train/val split.
- Sensor fusion engine combining enabled detectors with transparent confidence breakdown.
- Contact Accuracy Evaluation suite with ground-truth comparison, precision, recall, F1, confusion matrix, and mode recommendation.

### Phase 3 — Desktop Interaction
- Virtual Trackpad (Absolute & Relative modes, click/double-click/right-click/scroll/drag/pinch, sensitivity, acceleration, precision mode, safe test pad).
- Invisible Keyboard (QWERTY, Compact, Numpad, Calculator, Custom Shortcut, User-designed; dwell/tap/pinch selection; internal test editor; explicit toggle for OS-wide typing; no logging).
- Physical Music Controller (Play/Pause/Next/Prev/Vol/Mute/Seek + internal audio test player + OS adapter).
- Presentation Remote controls.
- Explicit OS automation adapters (`pynput`, native media keys, macOS/Windows/Linux detection).

### Phase 4 — Creative Tools
- Drawing Studio (Pencil, Pen, Brush, Highlighter, Eraser, Line, Rect, Circle, shape recognition, layers, undo/redo, Bezier smoothing, velocity-sensitive width, transparent/projector mode, PNG/SVG/PDF/JSON export).
- Virtual Musical Instruments (Piano with chords & sustain, Drum Pad, XY Synthesizer, String Instrument) with low-latency NumPy/sounddevice synthesis, recording, looping, metronome, WAV export.

### Phase 5 — Programmable Surfaces & Intelligence
- Custom Control Panel visual editor (Button, Toggle, Slider, Rotary Dial, XY Pad, Gesture Area, Scroll Region, Drawing Area, Key, Music Trigger, Multi-Action; drag/resize/snap; safe JSON import/export).
- Paper Mode (OpenCV perspective warp, adaptive threshold, contour/shape detection, manual correction, symbol suggestions).
- Gesture Studio (14 built-in static & dynamic gestures + custom demonstration recording, feature extraction, local classifier, DTW dynamic matching, unknown rejection).
- Multi-Surface mode (independent calibration/homography/mode/priority per surface, overlap guard).
- Automatic Recalibration (ArUco + ORB feature matching + RANSAC homography drift detection with safe pause fallback).

### Phase 6 — Production Readiness
- Live Vision full-screen monitoring with toggleable overlays and clean presentation mode.
- Real-time Diagnostics (camera FPS, inference FPS, processing latency, drops, CPU/RAM, confidence, jitter, exportable sanitized JSON/Markdown report).
- First-launch guided 5-step onboarding (Camera Selection, Position Diagram, Surface Selection, Calibration, Interaction Test).
- Automated test suite (unit + integration + synthetic fixtures + Qt UI tests).
- PyInstaller packaging spec, launcher scripts, and comprehensive documentation.
