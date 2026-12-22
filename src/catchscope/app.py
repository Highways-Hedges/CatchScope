from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from catchscope import APP_NAME, __version__


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="catchscope", description=f"{APP_NAME} endoscopy capture")
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {__version__}")
    parser.add_argument(
        "--quit-after-ms",
        type=int,
        default=0,
        metavar="MS",
        help="close by itself after this many milliseconds (used by the build checks)",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(list(sys.argv[1:] if argv is None else argv))
    if args.quit_after_ms < 0:
        print("--quit-after-ms must not be negative", file=sys.stderr)
        return 2

    # Imported here so that --version and --help work without a display.
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    from catchscope.capture.virtual_camera import VirtualCamera
    from catchscope.ui.main_window import MainWindow

    app = QApplication.instance() or QApplication([APP_NAME])
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)

    # Phase 0 has no capture backends yet, so the window shows the test picture.
    camera = VirtualCamera()
    window = MainWindow(camera)
    window.show()
    camera.start()
    if args.quit_after_ms:
        QTimer.singleShot(args.quit_after_ms, app.quit)
    code = app.exec()
    camera.stop()
    return code
