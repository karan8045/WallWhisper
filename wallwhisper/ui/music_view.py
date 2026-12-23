"""Physical Music Controller view with interactive zones, test player, and OS capability matrix."""

from __future__ import annotations

from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout, QWidget

from wallwhisper.core.application import WallWhisperEngine
from wallwhisper.ui.components.widgets import Card, section_header
from wallwhisper.ui.themes.dark import PALETTE


class MusicView(QWidget):
    def __init__(self, engine: WallWhisperEngine, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.engine = engine
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)
        root.addWidget(section_header("Music Controls", "Tap physical table zones to control playback & volume, with an internal preview player for testing."))

        status_card = Card(elevated=True)
        sl = QVBoxLayout(status_card)
        self._track_label = QLabel(engine.music.tracks[0])
        self._track_label.setObjectName("SectionTitle")
        self._state_label = QLabel("Stopped · Volume 72%")
        self._state_label.setObjectName("Muted")
        self._vol_bar = QProgressBar()
        self._vol_bar.setRange(0, 100)
        self._vol_bar.setValue(int(engine.music.volume * 100))
        sl.addWidget(self._track_label)
        sl.addWidget(self._state_label)
        sl.addWidget(self._vol_bar)
        root.addWidget(status_card)

        grid = QGridLayout()
        grid.setSpacing(10)
        buttons = [
            ("Previous Track", "prev_track", 0, 0),
            ("Play / Pause", "play_pause", 0, 1),
            ("Next Track", "next_track", 0, 2),
            ("Volume -", "volume_down", 1, 0),
            ("Mute", "mute", 1, 1),
            ("Volume +", "volume_up", 1, 2),
        ]
        for label, cmd, r, c in buttons:
            b = QPushButton(label)
            b.setMinimumHeight(64)
            if cmd == "play_pause":
                b.setObjectName("PrimaryButton")
            b.clicked.connect(lambda _=False, command=cmd: self._run_cmd(command))
            grid.addWidget(b, r, c)
        root.addLayout(grid)

        cap_card = Card()
        cl = QVBoxLayout(cap_card)
        cl.addWidget(QLabel("Native OS Media Control Support"))
        caps = engine.media.supported_commands()
        row = QHBoxLayout()
        for k, ok in caps.items():
            lbl = QLabel(f"{k.replace('_', ' ').title()}: {'Supported' if ok else 'Unavailable'}")
            lbl.setStyleSheet(f"color: {PALETTE['success'] if ok else PALETTE['warning']}; background: transparent;")
            row.addWidget(lbl)
        row.addStretch()
        cl.addLayout(row)
        root.addWidget(cap_card)
        root.addStretch()

    def _run_cmd(self, cmd: str) -> None:
        self.engine.music.execute(cmd)
        self.refresh()

    def refresh(self) -> None:
        m = self.engine.music
        self._track_label.setText(m.tracks[m.track_index])
        self._state_label.setText(f"{'Playing' if m.playing else 'Paused'} · Volume {int(m.volume * 100)}% · Last: {m.last_command}")
        self._vol_bar.setValue(int(m.volume * 100))
