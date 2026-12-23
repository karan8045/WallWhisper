# WallWhisper Architecture

## Overview

WallWhisper separates **hardware I/O**, **computer vision & geometry**, **contact/gesture intelligence**, **interaction state & routing**, **local storage**, and **desktop presentation** into strictly bounded Python packages.

```
Camera (OpenCV) ──► LatestFrameBuffer ──► Preprocessing (mirror, scale, timestamp)
                                                │
                                                ▼
                                     MediaPipe Hand Landmarker
                                                │
                                                ▼
                           HandIdentityTracker (persistent IDs)
                                                │
                                                ▼
                        FingertipTracker + Adaptive Smoothing (1€ / EMA / Kalman)
                                                │
                                                ▼
                      SurfaceCalibration / Homography (normalized [0,1]²)
                                                │
                        ┌───────────────────────┴──────────────────────┐
                        ▼                                              ▼
         ContactEngine (Sensor Fusion)                        GestureRecognizer
   (Motion + Depth + Posture + Shadow + Audio + ML)      (Static + Dynamic/DTW + Custom)
                        │                                              │
                        ▼                                              │
            ContactStateMachine (hysteresis/debounce)                  │
                        │                                              │
                        └───────────────────────┬──────────────────────┘
                                                ▼
                                     Centralized EventBus
                                                │
         ┌──────────────┬───────────────┬───────┴────────┬──────────────┐
         ▼              ▼               ▼                ▼              ▼
     Trackpad       Keyboard        Drawing          Music /       Custom Controls
                                    Studio         Instruments     & Presentation
         │              │               │                │              │
         └──────────────┴───────────────┴────────────────┴──────────────┘
                                                │
                                 EmergencyStop & Safety Gate
                              (App-only test mode by default!)
                                                │
                                                ▼
                           OS Automation (pynput / native media)
                                                │
                                                ▼
                                      PySide6 Desktop UI
```

## Threading Model
- **Capture thread** (`camera/capture.py`): Reads frames continuously via OpenCV, attaches monotonic timestamps (`time.monotonic()`), writes into `LatestFrameBuffer` (capacity = 1, overwrites stale frame so latency never accumulates).
- **Vision worker thread** (`core/application.py`): Consumes the latest frame at configurable target FPS, runs preprocessing, MediaPipe Hand Landmarker, identity tracking, smoothing, calibration projection, contact estimation, gesture recognition, and publishes standardized `InteractionEvent` instances.
- **Audio capture thread** (`audio/audio_capture.py`, optional): Streams short ring-buffered blocks via `sounddevice`, emits acoustic transient impulse timestamps into `AudioTapDetector` without persisting raw audio.
- **Audio playback stream** (`audio/playback.py`): Low-latency callback mixer synthesizing polyphonic piano, drums, XY synth, and plucked strings directly in NumPy.
- **Qt Main Thread** (`ui/`): Renders camera frames, overlays, interactive studios, and handles user input via queued signals/slots. No blocking vision or I/O runs on the UI thread.

## Data Flow Guarantees
1. **Mirrored Coordinate Consistency**: Horizontal flip occurs once in `FramePreprocessor` before hand tracking and calibration overlay rendering, so displayed pixels, picked corners, landmarks, and projected coordinates always share a single frame of reference.
2. **Raw vs Filtered Streams**: `TrackedHand` stores both `raw_landmarks` (for diagnostic drift measurement and training) and `filtered_landmarks` (for smooth cursor/stroke control).
3. **Fail-Safe Automation**: Any pause, `Escape` press, global emergency shortcut, camera disconnect, or prolonged `TRACKING_LOST` triggers `EmergencyStop`, calling `release_all()` on both mouse and keyboard controllers.
4. **Zero Arbitrary Code Execution**: Profile exports use schema-versioned JSON validated on import. Actions are resolved exclusively through an explicit allowlist in `automation/action_registry.py`. Personalized ML models are stored using structured JSON parameters / safe joblib metadata inside the user data directory with strict validation.

## Package Responsibilities
- `core/`: Application orchestrator, typed configuration, thread-safe `EventBus`, global runtime `StateManager`, macOS/Windows/Linux permission & capability helpers.
- `camera/`: Camera enumeration, threaded capture, single-slot `LatestFrameBuffer`, frame preprocessing and reconnection logic.
- `vision/`: MediaPipe Hand Landmarker wrapper (with clean fallback if model missing), persistent hand identity assignment, One Euro/EMA/Kalman filters, normalized geometric features, surface rectangle detection, Paper Mode OpenCV detector, and ArUco marker tracking.
- `calibration/`: 4-corner validation, OpenCV homography computation, multi-monitor/DPI coordinate mapping, checkerboard camera intrinsics, and ORB/ArUco drift auto-recalibration.
- `contact/`: Modular detectors implementing `ContactDetector`, weighted sensor fusion, scikit-learn personalized contact classifier, and 10-state contact state machine.
- `gestures/`: Built-in static poses, dynamic motion/DTW gestures, custom demonstration recorder, trainer, and unknown-rejecting recognizer.
- `interactions/`: Pure-logic engines for trackpad, keyboard, drawing studio, music controller, musical instruments, custom control panels, and presentation remote.
- `automation/`: Safe OS mouse/keyboard/media adapters, allowlisted action registry, emergency stop controller.
- `audio/`: Real-time NumPy synthesis, polyphonic playback mixer, and transient microphone tap detector.
- `storage/`: SQLite database with versioned migrations, portable JSON profile import/export with validation, and model persistence.
- `diagnostics/`: Live performance telemetry, labeled contact accuracy evaluation (precision, recall, F1, confusion matrix), and sanitized report exporter.
- `ui/`: Premium dark translucent PySide6 desktop interface with 13 navigation views, guided 5-step onboarding, custom QPainter visualizations, and presentation mode.
