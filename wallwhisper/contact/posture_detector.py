"""Finger posture detector evaluating joint angles, curl, extension, and impact shift."""

from __future__ import annotations

from wallwhisper.contact.base_detector import ContactContext, ContactEvidence


class PostureContactDetector:
    """Scores contact likelihood from index finger geometry and palm orientation."""

    name = "posture"

    def __init__(self) -> None:
        self._prev_pip: dict[int, float] = {}

    def estimate(self, ctx: ContactContext) -> ContactEvidence:
        f = ctx.hand.features
        hid = ctx.hand.hand_id
        prev_pip = self._prev_pip.get(hid, f.index_pip_angle)
        self._prev_pip[hid] = f.index_pip_angle
        pip_delta = abs(f.index_pip_angle - prev_pip)

        # Typical tapping/pressing index finger is extended toward surface,
        # with mild extension or slight impact hyperextension at DIP/PIP.
        idx_straight = 1.0 - max(0.0, min(1.0, (180.0 - f.index_pip_angle) / 90.0))
        others_curled = sum(
            0.25 for ext in (f.middle_extension, f.ring_extension, f.pinky_extension) if ext < 1.15
        )
        pointing_score = 0.55 * idx_straight + 0.45 * min(1.0, others_curled + 0.25)
        impact_bonus = min(0.25, pip_delta / 18.0)

        # Palm generally faces toward the surface (not fully sideways)
        palm_alignment = min(1.0, abs(f.palm_normal[2]) * 1.1 + 0.2)
        score = max(0.0, min(1.0, (0.7 * pointing_score + impact_bonus) * palm_alignment))

        return ContactEvidence(
            detector_name=self.name,
            score=score,
            confidence=0.52,
            available=True,
            details={
                "index_pip_deg": f.index_pip_angle,
                "pip_delta": pip_delta,
                "palm_nz": f.palm_normal[2],
            },
        )

    def reset(self) -> None:
        self._prev_pip.clear()
