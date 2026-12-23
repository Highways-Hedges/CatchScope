"""Real cameras and capture cards, through the operating system.

Any device the system lists as a camera works here: USB capture boxes, USB
scopes, and cards whose maker supplies a normal driver. Qt Multimedia is
loaded only when asked for, so the app still starts where it is missing.
"""

from __future__ import annotations

from PySide6.QtCore import QObject

from catchscope.capture.source import FrameSource, SourceInfo


def list_cameras() -> list[tuple[str, str]]:
    """(id, name) of every camera the system offers. Empty if none or no support."""
    try:
        from PySide6.QtMultimedia import QMediaDevices
    except ImportError:
        return []
    return [
        (bytes(d.id()).decode(errors="replace"), d.description())
        for d in QMediaDevices.videoInputs()
    ]


class SystemCamera(FrameSource):
    def __init__(self, device_id: str, parent: QObject | None = None) -> None:
        super().__init__(parent)
        from PySide6.QtMultimedia import QCamera, QMediaCaptureSession, QMediaDevices, QVideoSink

        device = next(
            (
                d
                for d in QMediaDevices.videoInputs()
                if bytes(d.id()).decode(errors="replace") == device_id
            ),
            None,
        )
        if device is None:
            raise LookupError("That camera is no longer connected")
        self._name = device.description()
        self._camera = QCamera(device, self)
        self._session = QMediaCaptureSession(self)
        self._sink = QVideoSink(self)
        self._session.setCamera(self._camera)
        self._session.setVideoSink(self._sink)
        self._sink.videoFrameChanged.connect(self._on_frame)
        self._camera.errorOccurred.connect(
            lambda _e, text: self.signal_lost.emit(text or "camera error")
        )
        self._size = (1920, 1080)
        self._fps = 30.0

    def info(self) -> SourceInfo:
        fmt = self._camera.cameraFormat()
        if not fmt.isNull():
            res = fmt.resolution()
            if res.width() > 0 and res.height() > 0:
                self._size = (res.width(), res.height())
            if fmt.maxFrameRate() > 0:
                self._fps = float(fmt.maxFrameRate())
        return SourceInfo(self._name, self._size[0], self._size[1], self._fps)

    def start(self) -> None:
        self._camera.start()

    def stop(self) -> None:
        self._camera.stop()

    def is_running(self) -> bool:
        return self._camera.isActive()

    def _on_frame(self, frame) -> None:
        image = frame.toImage()
        if not image.isNull():
            self._size = (image.width(), image.height())
            self.frame_ready.emit(image)
