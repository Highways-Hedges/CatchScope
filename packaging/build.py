"""Build the installable app folder with PyInstaller.

Run from the repository root:  python packaging/build.py
The result is in dist/CatchScope/ (dist/CatchScope.app on macOS).
"""

import os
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
            f"--add-data={ROOT / 'src' / 'catchscope' / 'assets'}{os.pathsep}catchscope/assets",
            # Only the Qt parts in use are bundled; this keeps the download small.
            "--hidden-import=PySide6.QtMultimedia",
            "--hidden-import=PySide6.QtPrintSupport",
            "--hidden-import=PySide6.QtSvg",
            "--hidden-import=PySide6.QtNetwork",
            # DICOM libraries find their parts at run time, so they are bundled whole.
            "--collect-all=pydicom",
            "--collect-all=pynetdicom",
            "--collect-all=pylibjpeg",
            "--collect-all=libjpeg",
            "--collect-all=openjpeg",
            "--exclude-module=PySide6.QtWebEngineCore",
            "--exclude-module=PySide6.QtWebEngineWidgets",
            "--exclude-module=PySide6.QtQml",
            "--exclude-module=PySide6.QtQuick",
            "--exclude-module=PySide6.Qt3DCore",
        ]
    )
