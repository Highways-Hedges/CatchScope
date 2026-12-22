"""Shows the live picture, scaled to fit, keeping its shape."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPainter, QPaintEvent
from PySide6.QtWidgets import QWidget


class PreviewWidget(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._frame: QImage | None = None
        self.setMinimumSize(320, 180)
        self.setAutoFillBackground(False)

    def show_frame(self, frame: QImage) -> None:
        if frame.isNull():
            return
        self._frame = frame
        self.update()

    def clear(self) -> None:
        self._frame = None
        self.update()

    def has_frame(self) -> bool:
        return self._frame is not None

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 (Qt name)
        painter = QPainter(self)
        painter.fillRect(self.rect(), Qt.GlobalColor.black)
        if self._frame is None:
            painter.setPen(Qt.GlobalColor.gray)
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "No video signal")
            return
        scaled = self._frame.size().scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio)
        x = (self.width() - scaled.width()) // 2
        y = (self.height() - scaled.height()) // 2
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawImage(
            self.rect().adjusted(x, y, -(self.width() - scaled.width() - x),
                                 -(self.height() - scaled.height() - y)),
            self._frame,
        )
