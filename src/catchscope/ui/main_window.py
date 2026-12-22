from __future__ import annotations

from PySide6.QtGui import QAction, QCloseEvent
from PySide6.QtWidgets import QLabel, QMainWindow, QMessageBox, QWidget

from catchscope import APP_NAME, INTENDED_USE, __version__
from catchscope.capture.source import FrameSource
from catchscope.ui.preview import PreviewWidget


class MainWindow(QMainWindow):
    def __init__(self, source: FrameSource | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} {__version__}")
        self.resize(1100, 700)

        self.preview = PreviewWidget(self)
        self.setCentralWidget(self.preview)

        self.source_label = QLabel("No video source")
        self.patient_label = QLabel("No patient selected")
        self.statusBar().addWidget(self.source_label)
        self.statusBar().addPermanentWidget(self.patient_label)

        help_menu = self.menuBar().addMenu("&Help")
        self.about_action = QAction(f"&About {APP_NAME}", self)
        self.about_action.triggered.connect(self.show_about)
        help_menu.addAction(self.about_action)

        self._source: FrameSource | None = None
        if source is not None:
            self.set_source(source)

    def set_source(self, source: FrameSource) -> None:
        if self._source is not None:
            self._source.stop()
            self._source.frame_ready.disconnect(self.preview.show_frame)
            self._source.signal_lost.disconnect(self._on_signal_lost)
        self._source = source
        source.frame_ready.connect(self.preview.show_frame)
        source.signal_lost.connect(self._on_signal_lost)
        self.source_label.setText(source.info().label())

    def about_text(self) -> str:
        return (
            f"{APP_NAME} {__version__}\n\n{INTENDED_USE}\n\n"
            "Free software under the GNU General Public License, version 3 or later. "
            "It comes with no warranty. The hospital is responsible for checking it "
            "in its own setting before clinical use."
        )

    def show_about(self) -> None:
        QMessageBox.about(self, f"About {APP_NAME}", self.about_text())

    def _on_signal_lost(self, reason: str) -> None:
        self.preview.clear()
        self.source_label.setText(f"Video signal lost: {reason}")

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 (Qt name)
        if self._source is not None:
            self._source.stop()
        super().closeEvent(event)
