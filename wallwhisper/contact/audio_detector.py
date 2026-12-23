"""Audio-assisted tap detector fusing acoustic impulses with fingertip deceleration."""

from __future__ import annotations

from wallwhisper.contact.base_detector import ContactContext, ContactEvidence
from wallwhisper.vision.landmark_features import INDEX_TIP


class AudioTapDetector:
    """Correlates transient microphone tap events with fingertip motion timestamps."""

    name = "audio"

    def __init__(self, sync_window_s: float = 0.14) -> None:
        self.sync_window_s = sync_window_s

    def estimate(self, ctx: ContactContext) -> ContactEvidence:
        if ctx.audio_impulse_ts is None:
            return ContactEvidence(self.name, 0.0, 0.0, available=False)

        dt = abs(ctx.timestamp - ctx.audio_impulse_ts)
        if dt > self.sync_window_s:
            return ContactEvidence(self.name, 0.0, 0.4, available=True, details={"dt_s": dt})

        tip = ctx.hand.tips.get(INDEX_TIP)
        motion_ok = tip is not None and tip.speed < 0.9
        proximity = 1.0 - (dt / max(self.sync_window_s, 1e-4))
        score = min(1.0, 0.55 + 0.45 * proximity) if motion_ok else 0.35 * proximity
        return ContactEvidence(
            detector_name=self.name,
            score=score,
            confidence=0.82 if motion_ok else 0.35,
            available=True,
            details={"dt_s": dt, "motion_ok": motion_ok},
        )

    def reset(self) -> None:
        pass
