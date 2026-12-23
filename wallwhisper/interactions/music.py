"""Physical music controller with zone mapping, native media adapter, and test player state."""

from __future__ import annotations

from dataclasses import dataclass

from wallwhisper.audio.playback import AudioEngine
from wallwhisper.audio.synthesis import synthesize_test_tone_loop
from wallwhisper.automation.media_controller import MediaController


@dataclass
class MusicZone:
    label: str
    command: str
    x: float
    y: float
    w: float
    h: float


DEFAULT_MUSIC_ZONES: list[MusicZone] = [
    MusicZone("Previous", "prev_track", 0.05, 0.25, 0.20, 0.35),
    MusicZone("Play / Pause", "play_pause", 0.28, 0.25, 0.24, 0.35),
    MusicZone("Next", "next_track", 0.55, 0.25, 0.20, 0.35),
    MusicZone("Mute", "mute", 0.78, 0.25, 0.17, 0.35),
    MusicZone("Vol -", "volume_down", 0.05, 0.68, 0.43, 0.20),
    MusicZone("Vol +", "volume_up", 0.52, 0.68, 0.43, 0.20),
]


class MusicControllerEngine:
    """Manages spatial music zones, internal preview player, and OS media execution."""

    def __init__(self, media: MediaController, audio: AudioEngine) -> None:
        self.media = media
        self.audio = audio
        self.zones = list(DEFAULT_MUSIC_ZONES)
        self.playing = False
        self.volume = 0.72
        self.track_index = 0
        self.tracks = ["Ambient Cmaj7 (Internal Test)", "Warm Pad Loop (Internal Test)", "Studio Pulse (Internal Test)"]
        self.last_command = "Ready"
        self._loop_buf = synthesize_test_tone_loop()

    def trigger_at(self, norm_x: float, norm_y: float) -> str | None:
        for z in self.zones:
            if z.x <= norm_x <= z.x + z.w and z.y <= norm_y <= z.y + z.h:
                self.execute(z.command)
                return z.command
        return None

    def execute(self, command: str) -> None:
        self.last_command = command
        if command == "play_pause":
            self.playing = not self.playing
            if self.playing:
                self.audio.play_buffer(self._loop_buf, gain=self.volume)
        elif command == "next_track":
            self.track_index = (self.track_index + 1) % len(self.tracks)
        elif command == "prev_track":
            self.track_index = (self.track_index - 1) % len(self.tracks)
        elif command == "volume_up":
            self.volume = min(1.0, self.volume + 0.08)
            self.audio.master_gain = self.volume
        elif command == "volume_down":
            self.volume = max(0.0, self.volume - 0.08)
            self.audio.master_gain = self.volume
        elif command == "mute":
            self.volume = 0.0 if self.volume > 0.0 else 0.72
            self.audio.master_gain = self.volume
        self.media.execute(command)
