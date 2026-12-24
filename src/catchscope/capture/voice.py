"""Record a spoken note with the microphone, kept with the case as a WAV file."""

from __future__ import annotations

import time
from pathlib import Path

from PySide6.QtCore import QEventLoop, QObject, QTimer, QUrl, Signal

EXTENSION = ".wav"


def microphones() -> list[str]:
    """Names of the microphones the system offers. Empty if none or no support."""
    try:
        from PySide6.QtMultimedia import QMediaDevices
    except ImportError:
        return []
    return [d.description() for d in QMediaDevices.audioInputs()]


class VoiceRecorder(QObject):
    failed = Signal(str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.recording = False
        self.path: Path | None = None
        self._started = 0.0
        self._parts: tuple = ()

    def elapsed(self) -> float:
        return time.monotonic() - self._started if self.recording else 0.0

    def start(self, path: Path) -> None:
        from PySide6.QtMultimedia import (
            QAudioInput,
            QMediaCaptureSession,
            QMediaDevices,
            QMediaFormat,
            QMediaRecorder,
        )

        if self.recording:
            raise RuntimeError("already recording")
        device = QMediaDevices.defaultAudioInput()
        if device.isNull():
            raise OSError("No microphone was found")
        path.parent.mkdir(parents=True, exist_ok=True)
        session = QMediaCaptureSession(self)
        mic = QAudioInput(device, self)
        recorder = QMediaRecorder(self)
        session.setAudioInput(mic)
        session.setRecorder(recorder)
        fmt = QMediaFormat(QMediaFormat.FileFormat.Wave)
        fmt.setAudioCodec(QMediaFormat.AudioCodec.Wave)
        recorder.setMediaFormat(fmt)
        recorder.setOutputLocation(QUrl.fromLocalFile(str(path)))
        recorder.errorOccurred.connect(self._on_error)
        self._parts = (session, mic, recorder)
        self.path = path
        self._started = time.monotonic()
        self.recording = True
        recorder.record()

    def stop(self) -> float:
        """Finish the file. Returns the length in seconds."""
        if not self.recording:
            return 0.0
        from PySide6.QtMultimedia import QMediaRecorder

        seconds = time.monotonic() - self._started
        self.recording = False
        recorder = self._parts[2]
        recorder.stop()
        if recorder.recorderState() != QMediaRecorder.RecorderState.StoppedState:
            loop = QEventLoop()
            recorder.recorderStateChanged.connect(loop.quit)
            QTimer.singleShot(5000, loop.quit)
            loop.exec()
        for part in self._parts:
            part.deleteLater()
        self._parts = ()
        return seconds

    def _on_error(self, _error, text: str) -> None:
        if self.recording:
            self.stop()
            self.failed.emit(text or "The recording stopped because of an error")
