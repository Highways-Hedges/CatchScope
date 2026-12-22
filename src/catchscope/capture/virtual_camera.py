"""A camera that needs no hardware.

It draws a moving test picture with a frame counter. Tests use it in place of
a capture card, and the app uses it as the demo picture. Frame N always looks
the same, so a test can check exactly what was captured.
"""

from __future__ import annotations

from PySide6.QtCore import QObject, QRect, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QImage, QPainter

from catchscope.capture.source import FrameSource, SourceInfo

_BARS = ("#c0c0c0", "#c0c000", "#00c0c0", "#00c000", "#c000c0", "#c00000", "#0000c0")


class VirtualCamera(FrameSource):
    def __init__(
        self,
        width: int = 1280,
        height: int = 720,
        fps: float = 30.0,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._info = SourceInfo("Virtual camera (test picture)", width, height, fps)
        self._index = 0
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.setInterval(max(1, round(1000 / fps)))
        self._timer.timeout.connect(self._tick)

    def info(self) -> SourceInfo:
        return self._info

    @property
    def frames_sent(self) -> int:
        return self._index

    def start(self) -> None:
        self._timer.start()

    def stop(self) -> None:
        self._timer.stop()

    def is_running(self) -> bool:
        return self._timer.isActive()

    def render_frame(self, index: int) -> QImage:
        """Draw frame ``index``. The same index always gives the same picture."""
        if index < 0:
            raise ValueError("index must not be negative")
        w, h = self._info.width, self._info.height
        image = QImage(w, h, QImage.Format.Format_RGB32)
        painter = QPainter(image)
        try:
            bar_w = w / len(_BARS)
            for i, colour in enumerate(_BARS):
                left = round(i * bar_w)
                painter.fillRect(QRect(left, 0, round((i + 1) * bar_w) - left, h), QColor(colour))
            # A white marker that sweeps left to right once every 2 seconds.
            period = max(1, round(self._info.fps * 2))
            marker_w = max(2, w // 64)
            x = round((index % period) / period * (w - marker_w))
            painter.fillRect(QRect(x, 0, marker_w, h), QColor("white"))
            band_h = max(24, h // 8)
            painter.fillRect(QRect(0, h - band_h, w, band_h), QColor("black"))
            font = QFont()
            font.setPixelSize(max(12, band_h // 2))
            painter.setFont(font)
            painter.setPen(QColor("white"))
            painter.drawText(
                QRect(0, h - band_h, w, band_h),
                Qt.AlignmentFlag.AlignCenter,
                f"CatchScope test picture · frame {index}",
            )
        finally:
            painter.end()
        return image

    def _tick(self) -> None:
        frame = self.render_frame(self._index)
        self._index += 1
        self.frame_ready.emit(frame)
