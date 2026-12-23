"""Entry point for WallWhisper desktop application."""

from __future__ import annotations

import argparse
import logging
import sys

from PySide6.QtWidgets import QApplication

from wallwhisper.camera.camera_manager import enumerate_cameras
from wallwhisper.core.application import WallWhisperEngine
from wallwhisper.ui.main_window import MainWindow


def configure_logging(debug: bool = False) -> None:
    logging.basicConfig(
        level=logging.DEBUG if debug else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="WallWhisper — Your surroundings are your interface.")
    parser.add_argument("--synthetic", action="store_true", help="Launch in explicitly labeled diagnostic synthetic frame mode.")
    parser.add_argument("--skip-onboarding", action="store_true", help="Skip the first-launch onboarding wizard.")
    parser.add_argument("--debug", action="store_true", help="Enable verbose debug logging.")
    args = parser.parse_args(argv)

    configure_logging(args.debug)
    app = QApplication(sys.argv)
    app.setApplicationName("WallWhisper")

    engine = WallWhisperEngine()
    synthetic = args.synthetic
    if not synthetic and not enumerate_cameras(max_index=2):
        logging.warning("No accessible webcam found; starting in diagnostic synthetic mode.")
        synthetic = True

    show_onboarding = (not args.skip_onboarding) and (not engine.config.onboarding_completed)
    win = MainWindow(engine, show_onboarding=show_onboarding)
    win.show()
    engine.start(synthetic=synthetic)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
