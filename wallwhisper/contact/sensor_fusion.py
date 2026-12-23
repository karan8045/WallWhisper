"""Sensor fusion engine combining enabled contact detectors with transparent confidence."""

from __future__ import annotations

from dataclasses import dataclass, field

from wallwhisper.contact.audio_detector import AudioTapDetector
from wallwhisper.contact.base_detector import ContactContext, ContactDetector, ContactEvidence
from wallwhisper.contact.contact_classifier import PersonalizedContactClassifier
from wallwhisper.contact.depth_estimator import CalibratedDepthEstimator
from wallwhisper.contact.motion_detector import MotionTapDetector
from wallwhisper.contact.posture_detector import PostureContactDetector
from wallwhisper.contact.shadow_detector import ShadowCueDetector
from wallwhisper.core.config import ContactConfig, InteractionMode


@dataclass(frozen=True)
class FusedContactResult:
    score: float
    confidence: float
    is_pressed_hint: bool
    method: str
    evidences: list[ContactEvidence] = field(default_factory=list)


class SensorFusionEngine:
    """Fuses enabled contact detectors according to the selected InteractionMode."""

    def __init__(self, config: ContactConfig) -> None:
        self.config = config
        self.motion = MotionTapDetector()
        self.depth = CalibratedDepthEstimator()
        self.posture = PostureContactDetector()
        self.shadow = ShadowCueDetector()
        self.audio = AudioTapDetector(sync_window_s=config.audio_sync_window_s)
        self.classifier = PersonalizedContactClassifier()

    def _active_detectors(self) -> list[tuple[ContactDetector, float]]:
        pairs: list[tuple[ContactDetector, float]] = []
        if self.config.enable_motion_detector:
            pairs.append((self.motion, self.config.weight_motion))
        if self.config.enable_depth_estimator:
            pairs.append((self.depth, self.config.weight_depth))
        if self.config.enable_posture_detector:
            pairs.append((self.posture, self.config.weight_posture))
        if self.config.enable_shadow_detector:
            pairs.append((self.shadow, self.config.weight_shadow))
        if self.config.enable_audio_detector:
            pairs.append((self.audio, self.config.weight_audio))
        if self.config.enable_classifier:
            pairs.append((self.classifier, self.config.weight_classifier))
        return pairs

    def evaluate(self, ctx: ContactContext) -> FusedContactResult:
        mode = self.config.interaction_mode

        # Mode A: Reliable thumb-index pinch
        if mode == InteractionMode.PINCH:
            ratio = ctx.hand.features.pinch_ratio
            span = max(0.05, self.config.pinch_release_ratio - self.config.pinch_press_ratio + 0.2)
            score = max(0.0, min(1.0, (self.config.pinch_release_ratio + 0.08 - ratio) / span))
            pressed = ratio <= self.config.pinch_press_ratio
            ev = ContactEvidence(
                detector_name="pinch",
                score=score,
                confidence=ctx.hand.confidence or 0.9,
                available=True,
                details={"pinch_ratio": ratio},
            )
            return FusedContactResult(score=score, confidence=ev.confidence, is_pressed_hint=pressed, method="pinch", evidences=[ev])

        # Mode C: Dwell / hover activation is handled inside ContactStateMachine
        if mode == InteractionMode.HOVER_DWELL:
            ev = ContactEvidence("hover_dwell", 0.0, 0.9, available=True)
            return FusedContactResult(score=0.0, confidence=0.9, is_pressed_hint=False, method="hover_dwell", evidences=[ev])

        # Monocular fusion / audio-assisted fusion
        evidences: list[ContactEvidence] = []
        weighted_sum = 0.0
        weight_total = 0.0

        for det, base_w in self._active_detectors():
            if mode == InteractionMode.AUDIO_ASSISTED and det.name == "audio":
                base_w = max(base_w, 0.45)
            ev = det.estimate(ctx)
            evidences.append(ev)
            if not ev.available or ev.confidence <= 0.0:
                continue
            eff_w = base_w * ev.confidence
            weighted_sum += ev.score * eff_w
            weight_total += eff_w

        if weight_total <= 1e-6:
            return FusedContactResult(
                score=0.0,
                confidence=0.0,
                is_pressed_hint=False,
                method=mode.value,
                evidences=evidences,
            )

        fused_score = max(0.0, min(1.0, weighted_sum / weight_total))
        fused_conf = min(0.95, weight_total / max(1.0, len(evidences) * 0.45))
        return FusedContactResult(
            score=fused_score,
            confidence=fused_conf,
            is_pressed_hint=fused_score >= self.config.press_threshold,
            method="audio_assisted" if mode == InteractionMode.AUDIO_ASSISTED else "monocular_fusion",
            evidences=evidences,
        )

    def reset(self) -> None:
        self.motion.reset()
        self.depth.reset()
        self.posture.reset()
        self.shadow.reset()
        self.audio.reset()
        self.classifier.reset()
