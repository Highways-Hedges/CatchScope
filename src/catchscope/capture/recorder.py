"""Record the live picture to a video file.

The file is Matroska (.mkv) with MPEG-4 video. Both are chosen for safety, not
size: the encoder is built into Qt on every system, so recording behaves the
same everywhere, and a Matroska file that is cut short by a crash or a power
cut still plays up to the last part that reached the disk.
"""

from __future__ import annotations

import time
from pathlib import Path

from PySide6.QtCore import QEventLoop, QObject, QSize, QTimer, QUrl, Signal
from PySide6.QtGui import QImage

EXTENSION = ".mkv"


class VideoRecorder(QObject):
    """Takes frames one at a time and writes them to a file."""

    failed = Signal(str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.recording = False
        self.path: Path | None = None
        self.frames = 0
        self.dropped = 0
        self._started = 0.0
        self._size = QSize()
        self._session = None
        self._input = None
        self._recorder = None

    def elapsed(self) -> float:
        return time.monotonic() - self._started if self.recording else 0.0

    def start(self, path: Path, size: QSize, fps: float = 25.0) -> None:
        from PySide6.QtMultimedia import (
            QMediaCaptureSession,
            QMediaFormat,
            QMediaRecorder,
            QVideoFrameInput,
        )

        if self.recording:
            raise RuntimeError("already recording")
        if size.isEmpty():
            raise ValueError("there is no picture to record")
        fmt = QMediaFormat(QMediaFormat.FileFormat.Matroska)
        codecs = fmt.supportedVideoCodecs(QMediaFormat.ConversionMode.Encode)
        for codec in (QMediaFormat.VideoCodec.MPEG4, QMediaFormat.VideoCodec.MotionJPEG):
            if codec in codecs:
                fmt.setVideoCodec(codec)
                break
        else:
            raise OSError("This computer has no video encoder that CatchScope can use")
        path.parent.mkdir(parents=True, exist_ok=True)
        # Encoders need even sizes.
        self._size = QSize(size.width() // 2 * 2, size.height() // 2 * 2)
        self._session = QMediaCaptureSession(self)
        self._input = QVideoFrameInput(self)
        self._recorder = QMediaRecorder(self)
        self._session.setVideoFrameInput(self._input)
        self._session.setRecorder(self._recorder)
        self._recorder.setMediaFormat(fmt)
        self._recorder.setQuality(QMediaRecorder.Quality.VeryHighQuality)
        self._recorder.setVideoResolution(self._size)
        self._recorder.setVideoFrameRate(fps)
        self._recorder.setOutputLocation(QUrl.fromLocalFile(str(path)))
        self._recorder.errorOccurred.connect(self._on_error)
        self.path = path
        self.frames = self.dropped = 0
        self._started = time.monotonic()
        self.recording = True
        self._recorder.record()

    def add_frame(self, image: QImage) -> None:
        if not self.recording or image.isNull():
            return
        from PySide6.QtCore import Qt
        from PySide6.QtMultimedia import QVideoFrame

        if image.size() != self._size:
            image = image.scaled(
                self._size,
                Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        frame = QVideoFrame(image.convertToFormat(QImage.Format.Format_RGBX8888))
        at = int((time.monotonic() - self._started) * 1_000_000)
        frame.setStartTime(at)
        frame.setEndTime(at + 40_000)
        if self._input.sendVideoFrame(frame):
            self.frames += 1
        else:
            self.dropped += 1

    def stop(self) -> float:
        """Finish the file. Returns the length of the recording in seconds."""
        if not self.recording:
            return 0.0
        from PySide6.QtMultimedia import QMediaRecorder

        seconds = time.monotonic() - self._started
        self.recording = False
        recorder = self._recorder
        recorder.stop()
        if recorder.recorderState() != QMediaRecorder.RecorderState.StoppedState:
            loop = QEventLoop()
            recorder.recorderStateChanged.connect(loop.quit)
            QTimer.singleShot(5000, loop.quit)
            loop.exec()
        for part in (self._session, self._input, self._recorder):
            part.deleteLater()
        self._session = self._input = self._recorder = None
        return seconds

    def _on_error(self, _error, text: str) -> None:
        if self.recording:
            self.stop()
            self.failed.emit(text or "The recording stopped because of an error")
