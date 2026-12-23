# Calibration Guide

## Why Calibration Matters
A webcam observes your physical surface in perspective. WallWhisper computes a planar **homography** mapping the four corners of your physical surface (table, wall, notebook, floor, or custom plane) into normalized surface coordinates `[0, 1] × [0, 1]`.

> **Important physical note:** A homography aligns points *lying on the plane*. It does not by itself measure fingertip height above the plane. Camera placement directly impacts contact estimation quality.

## Recommended Camera Positions
| Surface | Best Placement | Notes |
|---------|---------------|-------|
| **Table / Desk** | Side-oblique or 35–55° angled view | Strongly recommended for monocular tap/contact estimation because approach motion and posture change are visible. |
| **Wall** | Facing the wall slightly off-axis | Use Pinch-to-Draw or Dwell mode if perpendicular; an oblique angle improves touch estimation. |
| **Notebook / Paper** | Angled 45–60° facing page | Ideal for Invisible Keyboard and Paper Mode. Optional ArUco markers at corners handle slight notebook shifts. |
| **Overhead** | Directly above looking down | Great for 2D XY tracking, keyboard layout, and instruments—**hardest** for monocular tap detection. Prefer Pinch, Hover, or Audio-Assisted mode. |

## Four-Corner Calibration Steps
1. Open **Surface Calibration** (or Step D in Onboarding).
2. Select the corner selection method:
   - **Mouse Click**: Click Top-Left → Top-Right → Bottom-Right → Bottom-Left on the live camera feed.
   - **Fingertip Dwell**: Hold your index fingertip over each physical corner for ~1.2 seconds.
   - **Auto Rectangle**: Detects prominent high-contrast rectangular sheets (e.g., paper/notebook/desk mat).
   - **ArUco Markers**: Automatically locks onto printed marker IDs `0, 1, 2, 3` (`assets/templates/`).
3. WallWhisper validates:
   - Convex quadrilateral
   - Non-self-intersecting winding order
   - Minimum pixel area
   - Perspective conditioning (warns on extreme foreshortening)
4. Save the profile to SQLite (or export as versioned JSON for reuse).

## Optional Camera Intrinsic Calibration
Use **Checkerboard Calibration** to remove wide-angle webcam lens distortion before homography projection. Print a standard 9×6 inner-corner checkerboard, capture 10–15 varied poses, and save intrinsics to the camera profile.

## Automatic Recalibration & Drift Handling
When ArUco markers or ORB feature descriptors are visible, WallWhisper monitors homography drift. If the camera or surface shifts beyond the confidence threshold, interaction pauses automatically and prompts quick recalibration rather than sending inaccurate OS input.

## Display Scaling & Multi-Monitor
Normalized `[0, 1]²` surface coordinates automatically map through `CoordinateMapper` using Qt logical screen geometry, handling macOS Retina scaling, Windows DPI scaling, horizontal mirroring, and multi-monitor target selection.
