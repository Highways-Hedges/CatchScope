"""Build the installable app folder with PyInstaller.

Run from the repository root:  python packaging/build.py
The result is in dist/CatchScope/ (dist/CatchScope.app on macOS).
"""

from pathlib import Path

import PyInstaller.__main__

ROOT = Path(__file__).resolve().parent.parent

if __name__ == "__main__":
    PyInstaller.__main__.run(
        [
            str(ROOT / "packaging" / "launcher.py"),
            "--name=CatchScope",
            "--windowed",
            "--noconfirm",
            "--clean",
            f"--distpath={ROOT / 'dist'}",
            f"--workpath={ROOT / 'build'}",
            f"--specpath={ROOT / 'build'}",
            f"--paths={ROOT / 'src'}",
            # Only the Qt parts in use are bundled; this keeps the download small.
            "--exclude-module=PySide6.QtWebEngineCore",
            "--exclude-module=PySide6.QtWebEngineWidgets",
            "--exclude-module=PySide6.QtQml",
            "--exclude-module=PySide6.QtQuick",
            "--exclude-module=PySide6.Qt3DCore",
        ]
    )
