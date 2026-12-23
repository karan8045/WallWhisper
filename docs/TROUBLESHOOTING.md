# Troubleshooting

## Camera Not Detected or Permission Denied
- **macOS**: Open *System Settings → Privacy & Security → Camera* and enable your terminal / Python / WallWhisper app.
- **Windows**: Open *Settings → Privacy & Security → Camera* and allow desktop apps to access the camera.
- **Linux**: Ensure your user is in the `video` group (`groups $USER`) and `/dev/video0` exists.
- **External / Phone Cameras**: Verify no other app (Zoom, FaceTime, browser) holds an exclusive lock. Re-scan devices in **Settings → Camera** or **Onboarding**.

## Hand Tracking Not Detecting Hands
- Ensure the hand is fully inside the frame with adequate lighting and contrast against the surface.
- Avoid strong backlighting directly behind the hand.
- Verify `assets/models/hand_landmarker.task` exists. Run `python scripts/download_model.py` if missing.
- Lower inference resolution to `1280x720` or `640x480` on older hardware.

## High Latency or Low FPS
- Check **Diagnostics** to compare *Camera FPS* vs *Inference FPS* and *Processing Latency*.
- Reduce camera resolution or target inference FPS in **Settings → Performance**.
- Disable optional visual shadow cues when not needed.
- On laptops, plug into power to avoid CPU throttling.

## Unreliable Tap Detection
- Switch camera to a **side-oblique angle** (35–55°). Overhead cameras are poorly suited for monocular contact estimation.
- Record **Personalized Contact Calibration** samples (both touches and hovers across corners and center).
- Enable **Audio-Assisted Tap Detection** if working on a hard desk/table with a nearby mic.
- Use **Pinch-to-Click** or **Hover / Dwell** for dependable control in challenging lighting.

## System-Wide Mouse/Keyboard Not Moving
- Verify the **System-Wide Control** toggle is explicitly enabled in the header bar (starts OFF for safety).
- On macOS, grant **Accessibility** permission to your terminal/Python executable in *System Settings → Privacy & Security → Accessibility*.
- Check that **Emergency Pause** is not active.

## Cursor Jitter
- Increase smoothing in **Settings → Tracking** (One Euro Filter: lower `min_cutoff` for steadier slow movement, tune `beta` for responsiveness).
- Verify your surface calibration polygon covers a large enough pixel region and isn't severely skewed.
