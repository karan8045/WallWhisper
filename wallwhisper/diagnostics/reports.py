"""Sanitized diagnostic report export (never includes camera frames or sensitive input)."""

from __future__ import annotations

import json
import time
from dataclasses import asdict
from pathlib import Path

from wallwhisper.core.permissions import PlatformCapabilities
from wallwhisper.diagnostics.accuracy import EvaluationSummary
from wallwhisper.diagnostics.performance import PerformanceSnapshot


def export_diagnostic_report(
    destination: Path,
    perf: PerformanceSnapshot,
    caps: PlatformCapabilities,
    accuracy: EvaluationSummary | None = None,
) -> Path:
    report = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "privacy_note": "No camera frames, audio recordings, or typed text are included in this report.",
        "platform": asdict(caps),
        "software_performance": asdict(perf),
        "latency_disclaimer": "processing_latency_ms measures software processing time only, not full camera-to-display latency.",
        "accuracy_evaluation": asdict(accuracy) if accuracy else None,
    }
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return destination
