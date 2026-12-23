"""Integration tests verifying thread-safe synthetic engine lifecycle and Qt UI startup."""

from __future__ import annotations

import os
import time
from pathlib import Path

from wallwhisper.core.application import WallWhisperEngine
from wallwhisper.core.config import AppMode
from wallwhisper.storage.database import Database
from wallwhisper.ui.main_window import MainWindow


def test_engine_synthetic_lifecycle_and_clean_shutdown(tmp_path: Path) -> None:
    db = Database(tmp_path / "int.db")
    engine = WallWhisperEngine(db=db)
    frames = []
    engine.add_frame_callback(frames.append)
    engine.start(synthetic=True)
    time.sleep(0.35)
    engine.emergency.trigger("Integration test stop")
    assert engine.state.snapshot().paused is True
    assert engine.state.snapshot().system_control_enabled is False
    engine.stop()
    assert len(frames) >= 1
    assert frames[0].synthetic is True
    db.close()


def test_main_window_renders_all_13_views(qtbot, tmp_path: Path) -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    db = Database(tmp_path / "ui.db")
    engine = WallWhisperEngine(db=db)
    win = MainWindow(engine, show_onboarding=False)
    qtbot.addWidget(win)
    win.show()
    for mode in AppMode:
        win.navigate(mode)
    assert len(win.NAV_ITEMS) == 13
    win.close()
    db.close()
