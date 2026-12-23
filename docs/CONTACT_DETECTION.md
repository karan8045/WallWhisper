# Contact Detection Methodology & Limitations

## The Fundamental Monocular Limitation
A single RGB webcam projects 3D space onto a 2D image sensor. MediaPipe's landmark `z` coordinate is a **relative depth estimate centered at the wrist**, not a calibrated millimeter distance to a physical table or wall. No monocular webcam system can guarantee 100% physical contact detection across every camera angle, lighting setup, and hand pose.

WallWhisper addresses this honestly with **multi-modal contact estimation** plus **reliable fallback modes**.

## Interaction Modes
1. **Monocular Contact Fusion (Experimental)** — Combines multiple signals:
   - **Motion-Based Tap Detector**: Surface-directed approach velocity, rapid deceleration, brief dwell/stationary phase, reversal/withdrawal. Uses monotonic timestamps, never frame counts.
   - **Calibrated Relative Depth**: Hand-normalized landmark depth & scale features compared against user-recorded *touch* and *hover* samples across the surface.
   - **Finger Posture Analysis**: PIP/DIP/MCP joint angles, fingertip vector angle relative to palm plane, finger extension, and impact posture shift.
   - **Visual Surface Cues (Optional)**: Local brightness/shadow change and contour proximity around the fingertip, automatically attenuated when lighting variance makes it noisy.
   - **Personalized Classifier**: Local scikit-learn model (Logistic Regression / Random Forest / Gradient Boosting) trained on your calibration sessions using session-grouped train/validation splits to avoid leakage.
2. **Pinch-to-Click (Recommended Default for Reliability)** — Uses normalized thumb-index tip distance with hysteresis. Works accurately even from overhead or poor lighting.
3. **Hover / Dwell Activation** — Triggers when the fingertip stays inside a target zone radius for a configurable duration.
4. **Audio-Assisted Tap Detection (Optional)** — Requires explicit microphone permission. Detects sharp acoustic impulses in short rolling buffers, estimates ambient noise floor dynamically, and correlates impulse timestamps with fingertip deceleration. Audio is never recorded or saved.
5. **Stereo & Depth Interfaces (Extensible)** — Abstract `DepthProvider` / stereo triangulation hooks ready for calibrated dual-webcam or RGB-D sensor backends.

## Contact State Machine
```
NO_HAND ──► HOVER ──► APPROACHING ──► TOUCH_CANDIDATE ──► TOUCH_DOWN ──► HOLD / DRAG
  ▲           ▲                                                │              │
  │           └────────────────── COOLDOWN ◄── TOUCH_UP ◄──────┴──────────────┘
  └── TRACKING_LOST (cancels & releases buttons after grace timeout)
```

Separate `press_threshold` and `release_threshold` (hysteresis) prevent bounce/chatter. Prolonged tracking loss always cancels active drags and releases held OS mouse buttons.

## Measuring Real Accuracy
Use **Diagnostics → Accuracy Evaluation** to record labeled trials (single tap, double tap, hover, drag, withdrawal, accidental movement) against independent ground-truth labels. WallWhisper reports **Precision, Recall, F1, Confusion Matrix, Position Error, and Latency**, and compares enabled modes side-by-side—never estimating accuracy from detector confidence alone.
