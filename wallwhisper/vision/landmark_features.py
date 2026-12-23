"""Normalized geometric and kinematic feature extraction from 21 hand landmarks."""

from __future__ import annotations

import math
from dataclasses import dataclass

# Standard MediaPipe Hand landmark indices
WRIST = 0
THUMB_CMC, THUMB_MCP, THUMB_IP, THUMB_TIP = 1, 2, 3, 4
INDEX_MCP, INDEX_PIP, INDEX_DIP, INDEX_TIP = 5, 6, 7, 8
MIDDLE_MCP, MIDDLE_PIP, MIDDLE_DIP, MIDDLE_TIP = 9, 10, 11, 12
RING_MCP, RING_PIP, RING_DIP, RING_TIP = 13, 14, 15, 16
PINKY_MCP, PINKY_PIP, PINKY_DIP, PINKY_TIP = 17, 18, 19, 20

FINGERTIP_INDICES = (THUMB_TIP, INDEX_TIP, MIDDLE_TIP, RING_TIP, PINKY_TIP)

HAND_CONNECTIONS: tuple[tuple[int, int], ...] = (
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20),
    (0, 17),
)


def dist3(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2)


def dist2(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def joint_angle_deg(
    a: tuple[float, float, float],
    b: tuple[float, float, float],
    c: tuple[float, float, float],
) -> float:
    """Angle ABC in degrees (180 = fully straight)."""
    ux, uy, uz = a[0] - b[0], a[1] - b[1], a[2] - b[2]
    vx, vy, vz = c[0] - b[0], c[1] - b[1], c[2] - b[2]
    nu = math.sqrt(ux * ux + uy * uy + uz * uz)
    nv = math.sqrt(vx * vx + vy * vy + vz * vz)
    if nu < 1e-6 or nv < 1e-6:
        return 180.0
    cos_theta = max(-1.0, min(1.0, (ux * vx + uy * vy + uz * vz) / (nu * nv)))
    return math.degrees(math.acos(cos_theta))


def hand_scale(landmarks: list[tuple[float, float, float]]) -> float:
    """Reference scale using wrist-to-middle-MCP distance (rotation-tolerant)."""
    s = dist2(landmarks[WRIST], landmarks[MIDDLE_MCP])
    return max(s, 1e-4)


def palm_normal(landmarks: list[tuple[float, float, float]]) -> tuple[float, float, float]:
    """Approximate palm normal vector via cross product (WRIST->INDEX_MCP) x (WRIST->PINKY_MCP)."""
    w = landmarks[WRIST]
    i = landmarks[INDEX_MCP]
    p = landmarks[PINKY_MCP]
    ax, ay, az = i[0] - w[0], i[1] - w[1], i[2] - w[2]
    bx, by, bz = p[0] - w[0], p[1] - w[1], p[2] - w[2]
    nx = ay * bz - az * by
    ny = az * bx - ax * bz
    nz = ax * by - ay * bx
    norm = math.sqrt(nx * nx + ny * ny + nz * nz)
    if norm < 1e-6:
        return (0.0, 0.0, -1.0)
    return (nx / norm, ny / norm, nz / norm)


@dataclass(frozen=True)
class HandFeatures:
    scale: float
    pinch_ratio: float
    index_extension: float
    middle_extension: float
    ring_extension: float
    pinky_extension: float
    thumb_extension: float
    index_pip_angle: float
    index_dip_angle: float
    middle_pip_angle: float
    finger_extended: tuple[bool, bool, bool, bool, bool]
    palm_normal: tuple[float, float, float]
    index_rel_z: float
    index_curl: float
    wrist_xy: tuple[float, float]
    index_tip_xy: tuple[float, float]

    def to_vector(self) -> list[float]:
        """Fixed-length numeric feature vector for ML classifiers."""
        return [
            self.scale,
            self.pinch_ratio,
            self.index_extension,
            self.middle_extension,
            self.ring_extension,
            self.pinky_extension,
            self.thumb_extension,
            self.index_pip_angle / 180.0,
            self.index_dip_angle / 180.0,
            self.middle_pip_angle / 180.0,
            self.palm_normal[0],
            self.palm_normal[1],
            self.palm_normal[2],
            self.index_rel_z,
            self.index_curl,
        ]


def extract_hand_features(landmarks: list[tuple[float, float, float]]) -> HandFeatures:
    """Compute rotation- and scale-tolerant features from 21 hand landmarks."""
    scale = hand_scale(landmarks)
    pinch_ratio = dist2(landmarks[THUMB_TIP], landmarks[INDEX_TIP]) / scale

    def ext(mcp: int, pip: int, tip: int) -> float:
        return dist2(landmarks[WRIST], landmarks[tip]) / max(dist2(landmarks[WRIST], landmarks[pip]), 1e-4)

    thumb_ext = dist2(landmarks[THUMB_TIP], landmarks[PINKY_MCP]) / max(
        dist2(landmarks[THUMB_MCP], landmarks[PINKY_MCP]), 1e-4
    )
    idx_ext = ext(INDEX_MCP, INDEX_PIP, INDEX_TIP)
    mid_ext = ext(MIDDLE_MCP, MIDDLE_PIP, MIDDLE_TIP)
    rng_ext = ext(RING_MCP, RING_PIP, RING_TIP)
    pnk_ext = ext(PINKY_MCP, PINKY_PIP, PINKY_TIP)

    idx_pip = joint_angle_deg(landmarks[INDEX_MCP], landmarks[INDEX_PIP], landmarks[INDEX_DIP])
    idx_dip = joint_angle_deg(landmarks[INDEX_PIP], landmarks[INDEX_DIP], landmarks[INDEX_TIP])
    mid_pip = joint_angle_deg(landmarks[MIDDLE_MCP], landmarks[MIDDLE_PIP], landmarks[MIDDLE_DIP])
    rng_pip = joint_angle_deg(landmarks[RING_MCP], landmarks[RING_PIP], landmarks[RING_DIP])
    pnk_pip = joint_angle_deg(landmarks[PINKY_MCP], landmarks[PINKY_PIP], landmarks[PINKY_DIP])

    extended = (
        thumb_ext > 1.18,
        idx_ext > 1.12 and idx_pip > 135.0,
        mid_ext > 1.12 and mid_pip > 135.0,
        rng_ext > 1.10 and rng_pip > 130.0,
        pnk_ext > 1.08 and pnk_pip > 130.0,
    )

    p_norm = palm_normal(landmarks)
    idx_rel_z = (landmarks[INDEX_TIP][2] - landmarks[WRIST][2]) / scale
    idx_curl = 1.0 - max(0.0, min(1.0, (idx_pip + idx_dip) / 360.0))

    return HandFeatures(
        scale=scale,
        pinch_ratio=pinch_ratio,
        index_extension=idx_ext,
        middle_extension=mid_ext,
        ring_extension=rng_ext,
        pinky_extension=pnk_ext,
        thumb_extension=thumb_ext,
        index_pip_angle=idx_pip,
        index_dip_angle=idx_dip,
        middle_pip_angle=mid_pip,
        finger_extended=extended,
        palm_normal=p_norm,
        index_rel_z=idx_rel_z,
        index_curl=idx_curl,
        wrist_xy=(landmarks[WRIST][0], landmarks[WRIST][1]),
        index_tip_xy=(landmarks[INDEX_TIP][0], landmarks[INDEX_TIP][1]),
    )


def normalize_pose_vector(landmarks: list[tuple[float, float, float]]) -> list[float]:
    """Translate wrist to origin and divide by hand scale for custom gesture matching."""
    w = landmarks[WRIST]
    scale = hand_scale(landmarks)
    vec: list[float] = []
    for x, y, z in landmarks:
        vec.extend(((x - w[0]) / scale, (y - w[1]) / scale, (z - w[2]) / scale))
    return vec
