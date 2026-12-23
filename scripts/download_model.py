"""Download the official MediaPipe Hand Landmarker task model."""

from __future__ import annotations

import urllib.request
from pathlib import Path

MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/latest/hand_landmarker.task"
)
MODEL_DEST = Path(__file__).resolve().parents[1] / "assets" / "models" / "hand_landmarker.task"


def main() -> None:
    if MODEL_DEST.exists():
        print(f"Model already present: {MODEL_DEST} ({MODEL_DEST.stat().st_size / 1e6:.2f} MB)")
        return
    MODEL_DEST.parent.mkdir(parents=True, exist_ok=True)
    print(f"Downloading MediaPipe Hand Landmarker from {MODEL_URL}...")
    urllib.request.urlretrieve(MODEL_URL, MODEL_DEST)
    print(f"Saved model to {MODEL_DEST} ({MODEL_DEST.stat().st_size / 1e6:.2f} MB)")


if __name__ == "__main__":
    main()
