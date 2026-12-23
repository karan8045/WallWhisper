# Manual Hardware Verification Checklist

Automated tests verify math, geometry, state transitions, storage, ML training, audio synthesis, and UI construction using synthetic fixtures. Complete this checklist with a **real webcam** to validate physical performance:

- [ ] Built-in webcam enumerates correctly and streams smoothly at 720p (~30 FPS).
- [ ] External USB / Continuity phone webcam can be switched live without freezing.
- [ ] Horizontal mirroring aligns hand movement, calibration overlay, and surface coordinates.
- [ ] MediaPipe Hand Landmarker tracks 1 and 2 hands smoothly; identity stays stable when hands cross.
- [ ] 4-corner calibration validates and maps physical table corners accurately to canvas/screen corners.
- [ ] Pinch-to-Click triggers clean single click, double click, and drag in Drawing Studio.
- [ ] Hover / Dwell ring fills accurately and activates virtual keyboard keys without bounce.
- [ ] Angled (35°–55°) camera improves Monocular Contact tap separation vs overhead camera.
- [ ] Optional microphone audio-assisted tap detection detects desk taps without saving recordings.
- [ ] Tracking loss while dragging releases held mouse buttons within grace timeout.
- [ ] `Escape` key and top-bar Pause button halt all interactions immediately.
- [ ] Camera LED turns off immediately on application exit (clean release).
- [ ] Virtual instruments (Piano, Drums, XY Synth, Strings) play audibly with low latency.
- [ ] Paper Mode detects hand-drawn rectangles/circles/sliders on white paper.
- [ ] Diagnostics → Accuracy Evaluation logs real labeled trials and produces honest F1 metrics.
