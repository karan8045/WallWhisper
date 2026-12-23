"""Contact accuracy evaluation against independent ground-truth labels."""

from __future__ import annotations

import math
from dataclasses import dataclass, field


@dataclass
class EvaluationTrial:
    trial_type: str  # "single_tap" | "hover" | "drag" | "accidental"
    ground_truth_touch: bool
    predicted_touch: bool
    position_error_norm: float = 0.0
    latency_ms: float | None = None
    mode: str = "pinch"


@dataclass(frozen=True)
class EvaluationSummary:
    mode: str
    total_trials: int
    tp: int
    fp: int
    tn: int
    fn: int
    precision: float
    recall: float
    f1: float
    mean_position_error: float
    mean_latency_ms: float | None
    confusion_matrix: tuple[tuple[int, int], tuple[int, int]] = field(default=((0, 0), (0, 0)))

    def recommendation_note(self) -> str:
        if self.total_trials < 6:
            return "Collect at least 6 labeled trials for a meaningful recommendation."
        if self.f1 >= 0.85:
            return f"Strong performance ({self.f1:.0%} F1). Recommended for daily interaction."
        if self.f1 >= 0.65:
            return f"Moderate performance ({self.f1:.0%} F1). Try angle adjustment or Pinch-to-Click."
        return f"Low reliability ({self.f1:.0%} F1). Switch to Pinch-to-Click or Hover / Dwell."


class AccuracyEvaluator:
    """Computes genuine Precision, Recall, F1, and Confusion Matrices from labeled trials."""

    def __init__(self) -> None:
        self.trials: list[EvaluationTrial] = []

    def add_trial(self, trial: EvaluationTrial) -> None:
        self.trials.append(trial)

    def clear(self) -> None:
        self.trials.clear()

    def summarize(self, mode: str | None = None) -> EvaluationSummary:
        subset = [t for t in self.trials if (mode is None or t.mode == mode)]
        tp = sum(1 for t in subset if t.ground_truth_touch and t.predicted_touch)
        fp = sum(1 for t in subset if not t.ground_truth_touch and t.predicted_touch)
        tn = sum(1 for t in subset if not t.ground_truth_touch and not t.predicted_touch)
        fn = sum(1 for t in subset if t.ground_truth_touch and not t.predicted_touch)
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
        errs = [t.position_error_norm for t in subset if math.isfinite(t.position_error_norm)]
        lats = [t.latency_ms for t in subset if t.latency_ms is not None]
        return EvaluationSummary(
            mode=mode or "all",
            total_trials=len(subset),
            tp=tp,
            fp=fp,
            tn=tn,
            fn=fn,
            precision=precision,
            recall=recall,
            f1=f1,
            mean_position_error=(sum(errs) / len(errs)) if errs else 0.0,
            mean_latency_ms=(sum(lats) / len(lats)) if lats else None,
            confusion_matrix=((tn, fp), (fn, tp)),
        )

    def compare_modes(self) -> dict[str, EvaluationSummary]:
        modes = sorted({t.mode for t in self.trials})
        return {m: self.summarize(m) for m in modes}

    def best_mode(self) -> str | None:
        comparison = self.compare_modes()
        if not comparison:
            return None
        return max(comparison.items(), key=lambda kv: kv[1].f1)[0]
