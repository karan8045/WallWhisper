# Privacy & Safety

## Local-First Guarantees
- **100% Local Processing**: Every camera frame, hand landmark, audio transient, ML model, and drawing stays strictly on your computer.
- **Zero Cloud / Zero Telemetry**: No analytics, no crash uploads, no paid APIs, no mandatory accounts. Works completely offline after installing dependencies and downloading the MediaPipe model.
- **No Recording by Default**: Camera frames and microphone audio buffers are processed in memory and discarded immediately.
- **No Keylogging**: Virtual keyboard input is never logged to disk or transmitted anywhere.
- **Safe Profile Imports**: Portable profiles use validated, versioned JSON schemas. Arbitrary serialized Python objects (`pickle`) are never executed from imported files.
- **Allowlisted Actions**: Custom control panels can only execute explicitly registered, user-approved actions.

## Permissions
- **Camera**: Requested explicitly when starting live vision or onboarding. Released cleanly on pause or application exit.
- **Microphone (Optional)**: Disabled by default. Enabled only if you opt into Audio-Assisted Tap Detection.
- **OS Accessibility / Input Monitoring**: Required on macOS (and depending on desktop environment on Linux) only if you explicitly enable **System-Wide Control**. WallWhisper never attempts to bypass OS permission dialogs.

## Safety Controls
- **App-Only Test Mode by Default**: WallWhisper always starts without controlling your OS mouse or keyboard until you explicitly toggle System-Wide Control.
- **Emergency Stop**:
  - Press `Escape` to pause all interactions immediately.
  - Global emergency shortcut (`Ctrl+Shift+Space` / configurable) halts automation even when another app has focus.
  - Visible **Pause / Emergency Stop** button always remains accessible in the top header bar.
- **Automatic Release**: Pausing, disconnecting the camera, or losing hand tracking automatically releases held mouse buttons and modifier keys.
- **Data Deletion**: Delete individual profiles, trained models, or all local data anytime from **Settings → Privacy & Data**.
