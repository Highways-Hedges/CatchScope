from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from catchscope import APP_NAME, __version__


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="catchscope", description=f"{APP_NAME} endoscopy and X-ray capture"
    )
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {__version__}")
    parser.add_argument(
        "--quit-after-ms",
        type=int,
        default=0,
        metavar="MS",
        help="close by itself after this many milliseconds (used by the build checks)",
    )
    parser.add_argument(
        "--check-dicom",
        action="store_true",
        help="check that X-ray (DICOM) pictures can be read, then close (used by the build checks)",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(list(sys.argv[1:] if argv is None else argv))
    if args.quit_after_ms < 0:
        print("--quit-after-ms must not be negative", file=sys.stderr)
        return 2

    if args.check_dicom:
        from catchscope.dicom import self_check

        problem = self_check()
        if problem:
            print(problem, file=sys.stderr)
        return 1 if problem else 0

    # Imported here so that --version and --help work without a display.
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    from catchscope.ui.main_window import MainWindow

    app = QApplication.instance() or QApplication([APP_NAME])
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)

    load_font(app)
    window = MainWindow()
    window.show()
    if args.quit_after_ms:
        QTimer.singleShot(args.quit_after_ms, app.quit)
    return app.exec()


def load_font(app) -> None:
    """Use the bundled Anek Latin font. The app still works if it is missing."""
    from pathlib import Path

    from PySide6.QtGui import QFont, QFontDatabase

    from catchscope.theme import FONT_FAMILY

    path = Path(__file__).parent / "assets" / "AnekLatin.ttf"
    if path.exists() and QFontDatabase.addApplicationFont(str(path)) >= 0:
        font = QFont(FONT_FAMILY)
        font.setPixelSize(16)
        app.setFont(font)
