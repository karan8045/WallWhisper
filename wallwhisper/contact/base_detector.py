"""Abstract base protocol and interfaces for contact detectors & depth sensors."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

from wallwhisper.vision.hand_tracker import TrackedHand


@dataclass(frozen=True)
class ContactEvidence:
    """Output of a single contact detector module."""

    detector_name: str
    score: float  # [0..1] likelihood of contact
    confidence: float  # [0..1] reliability of this measurement
    available: bool = True
    details: dict[str, Any] = field(default_factory=dict)


@dataclass
class ContactContext:
    hand: TrackedHand
    surface_xy: tuple[float, float]
    timestamp: float
    frame_bgr: Any = None
    audio_impulse_ts: float | None = None


class ContactDetector(Protocol):
    name: str

    def estimate(self, ctx: ContactContext) -> ContactEvidence: ...
    def reset(self) -> None: ...


class DepthProvider(Protocol):
    """Extensible interface for optional stereo or RGB-D depth cameras."""

    def get_fingertip_distance_m(self, hand: TrackedHand, surface_id: str) -> float | None: ...
