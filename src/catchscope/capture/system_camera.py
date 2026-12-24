"""Real cameras and capture cards, through the operating system.

Any device the system lists as a camera works here: USB capture boxes, USB
scopes, and cards whose maker supplies a normal driver. Qt Multimedia is
loaded only when asked for, so the app still starts where it is missing.
"""

from __future__ import annotations

from PySide6.QtCore import QCoreApplication, QObject

from catchscope.capture.source import FrameSource, SourceInfo

_watcher = None


def watcher():
    """The one object that knows which cameras are connected, or None without support.

    It is kept alive for the whole run. Qt only hears about a card being plugged
    in, unplugged or freed by another program while such an object exists, so
    asking afresh each time is not enough: the answer would be the list from
    when the app started.
    """
    global _watcher
    if _watcher is None:
        try:
            from PySide6.QtMultimedia import QMediaDevices
        except ImportError:
            return None
        _watcher = QMediaDevices(QCoreApplication.instance())
    return _watcher


def list_cameras() -> list[tuple[str, str]]:
    """(id, name) of every camera the system offers now. Empty if none or no support."""
    w = watcher()
    if w is None:
        return []
    return [(bytes(d.id()).decode(errors="replace"), d.description()) for d in w.videoInputs()]


def open_camera(device_id: str, parent: QObject | None = None) -> FrameSource:
    return SystemCamera(device_id, parent)


def plain_error(text: str) -> str:
    """Turn a camera error from the system into words a user can act on."""
    low = text.lower()
    if (
        "lack of hardware resources" in low
        or "in use" in low
        or "busy" in low
        or "access is denied" in low
        or "0xc00d3704" in low
    ):
        return (
            "The capture card is being used by another program, or is not ready. "
            "Close other capture software and wait a moment"
        )
    if "no longer connected" in low or "not found" in low or "disconnected" in low:
        return "The capture card is not connected"
    return text or "The capture card stopped sending a picture"


# How many times each card failed to start, so the next try uses another format.
_failed_starts: dict[str, int] = {}


def ranked_formats(formats: list) -> list:
    """Largest picture first, then the highest frame rate. Each size is listed once."""
    best: dict[tuple[int, int], object] = {}
    for f in formats:
        size = (f.resolution().width(), f.resolution().height())
        if size[0] <= 0 or size[1] <= 0:
            continue
        if size not in best or f.maxFrameRate() > best[size].maxFrameRate():
            best[size] = f
    return [best[k] for k in sorted(best, key=lambda wh: (wh[0] * wh[1], wh[0]), reverse=True)]


class SystemCamera(FrameSource):
    def __init__(self, device_id: str, parent: QObject | None = None) -> None:
        super().__init__(parent)
        from PySide6.QtMultimedia import QCamera, QMediaCaptureSession, QVideoSink

        device = next(
            (
                d
                for d in watcher().videoInputs()
                if bytes(d.id()).decode(errors="replace") == device_id
            ),
            None,
        )
        if device is None:
            raise LookupError("That camera is no longer connected")
        self._id = device_id
        self._name = device.description()
        self._camera = QCamera(device, self)
        # Ask for a format the card itself offers. After a failed start the next
        # one down is tried, in case the card cannot deliver its largest.
        formats = ranked_formats(list(device.videoFormats()))
        if formats:
            self._camera.setCameraFormat(formats[_failed_starts.get(device_id, 0) % len(formats)])
        self._session = QMediaCaptureSession(self)
        self._sink = QVideoSink(self)
        self._session.setCamera(self._camera)
        self._session.setVideoSink(self._sink)
        self._sink.videoFrameChanged.connect(self._on_frame)
        self._camera.errorOccurred.connect(self._on_error)
        self._size = (0, 0)  # not known until the card says, or the first frame arrives
        self._fps = 0.0
        self._got_frame = False

    def info(self) -> SourceInfo:
        fmt = self._camera.cameraFormat()
        if not self._got_frame and not fmt.isNull():
            res = fmt.resolution()
            if res.width() > 0 and res.height() > 0:
                self._size = (res.width(), res.height())
        if not fmt.isNull() and fmt.maxFrameRate() > 0:
            self._fps = float(fmt.maxFrameRate())
        return SourceInfo(self._name, self._size[0], self._size[1], self._fps)

    def start(self) -> None:
        self._camera.start()

    def stop(self) -> None:
        self._camera.stop()

    def is_running(self) -> bool:
        return self._camera.isActive()

    def _on_error(self, _error, text: str) -> None:
        if not self._got_frame:
            _failed_starts[self._id] = _failed_starts.get(self._id, 0) + 1
        self.signal_lost.emit(plain_error(text))

    def _on_frame(self, frame) -> None:
        image = frame.toImage()
        if not image.isNull():
            if not self._got_frame:
                self._got_frame = True
                _failed_starts.pop(self._id, None)  # this format works; keep using it
            self._size = (image.width(), image.height())
            self.frame_ready.emit(image)
