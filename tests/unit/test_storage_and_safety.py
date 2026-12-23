"""Unit tests for SQLite persistence, strict profile validation, emergency stop, and accuracy evaluation."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from wallwhisper.automation.emergency_stop import EmergencyStopController
from wallwhisper.diagnostics.accuracy import AccuracyEvaluator, EvaluationTrial
from wallwhisper.storage.database import Database
from wallwhisper.storage.profiles import ProfileValidationError, export_profile_json, import_profile_json


def test_profile_storage_and_roundtrip(tmp_path: Path) -> None:
    db = Database(tmp_path / "test.db")
    profile = {
        "id": "p1",
        "name": "Studio Desk",
        "surface_type": "table",
        "mode": "trackpad",
        "corners": [[0.1, 0.1], [0.9, 0.1], [0.9, 0.9], [0.1, 0.9]],
    }
    db.upsert_surface_profile(profile)
    loaded = db.list_surface_profiles()
    assert len(loaded) == 1 and loaded[0]["name"] == "Studio Desk"

    exported = export_profile_json(loaded[0], tmp_path / "desk.json")
    imported = import_profile_json(exported)
    assert imported["name"] == "Studio Desk"
    db.close()


def test_rejects_invalid_profile_json(tmp_path: Path) -> None:
    bad_file = tmp_path / "bad.json"
    bad_file.write_text(json.dumps({"name": "Evil", "corners": [[0, 0]], "schema_version": 99}))
    with pytest.raises(ProfileValidationError):
        import_profile_json(bad_file)


def test_emergency_stop_triggers_callback() -> None:
    reasons: list[str] = []
    stop = EmergencyStopController(reasons.append)
    stop.trigger("Escape pressed")
    assert reasons == ["Escape pressed"]


def test_accuracy_evaluator_metrics() -> None:
    ev = AccuracyEvaluator()
    for _ in range(3):
        ev.add_trial(EvaluationTrial("tap", True, True, mode="pinch"))
        ev.add_trial(EvaluationTrial("hover", False, False, mode="pinch"))
    ev.add_trial(EvaluationTrial("hover", False, True, mode="pinch"))
    ev.add_trial(EvaluationTrial("tap", True, False, mode="pinch"))
    s = ev.summarize("pinch")
    assert (s.tp, s.fp, s.tn, s.fn) == (3, 1, 3, 1)
    assert abs(s.precision - 0.75) < 1e-6
    assert abs(s.recall - 0.75) < 1e-6
    assert abs(s.f1 - 0.75) < 1e-6
