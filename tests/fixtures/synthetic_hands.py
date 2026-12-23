"""Synthetic landmark generators for deterministic, hardware-independent testing."""

from __future__ import annotations


def make_hand_landmarks(
    wrist: tuple[float, float, float] = (0.5, 0.75, 0.0),
    *,
    index_extended: bool = True,
    middle_extended: bool = True,
    ring_extended: bool = True,
    pinky_extended: bool = True,
    thumb_extended: bool = True,
    pinch: bool = False,
    tip_offset: tuple[float, float, float] = (0.0, 0.0, 0.0),
    scale: float = 0.2,
) -> list[tuple[float, float, float]]:
    wx, wy, wz = wrist
    s = scale

    def finger(dx: float, extended: bool, curl_y: float = -0.35) -> list[tuple[float, float, float]]:
        mcp = (wx + dx * s, wy - 0.9 * s, wz)
        if extended:
            return [
                mcp,
                (mcp[0], mcp[1] - 0.35 * s, wz),
                (mcp[0], mcp[1] - 0.65 * s, wz),
                (mcp[0], mcp[1] - 0.92 * s, wz),
            ]
        return [
            mcp,
            (mcp[0], mcp[1] - 0.20 * s, wz - 0.05 * s),
            (mcp[0], mcp[1] + 0.05 * s, wz - 0.10 * s),
            (mcp[0], mcp[1] + 0.22 * s, wz - 0.12 * s),
        ]

    # Thumb
    if thumb_extended:
        thumb = [
            (wx - 0.25 * s, wy - 0.20 * s, wz),
            (wx - 0.45 * s, wy - 0.42 * s, wz),
            (wx - 0.68 * s, wy - 0.65 * s, wz),
            (wx - 0.85 * s, wy - 0.90 * s, wz),
        ]
    else:
        thumb = [
            (wx - 0.22 * s, wy - 0.20 * s, wz),
            (wx - 0.28 * s, wy - 0.35 * s, wz),
            (wx - 0.15 * s, wy - 0.48 * s, wz),
            (wx - 0.02 * s, wy - 0.50 * s, wz),
        ]

    idx = finger(-0.28, index_extended)
    mid = finger(-0.08, middle_extended)
    rng = finger(0.12, ring_extended)
    pnk = finger(0.32, pinky_extended)

    # Apply index tip offset
    ix, iy, iz = idx[3]
    idx[3] = (ix + tip_offset[0], iy + tip_offset[1], iz + tip_offset[2])

    if pinch:
        tx, ty, tz = idx[3]
        thumb[3] = (tx + 0.01 * s, ty + 0.01 * s, tz)

    return [wrist, *thumb, *idx, *mid, *rng, *pnk]
