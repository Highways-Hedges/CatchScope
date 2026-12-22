"""The one interface every capture backend implements.

The rest of the app only ever talks to a FrameSource, so a backend (system
camera, FFmpeg, GStreamer, virtual camera) can be swapped without touching
the screens.
"""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QImage


@dataclass(frozen=True)
class SourceInfo:
    """What a source is delivering right now."""

    name: str
    width: int
    height: int
    fps: float

    def __post_init__(self) -> None:
        if self.width <= 0 or self.height <= 0:
            raise ValueError("width and height must be positive")
        if self.fps <= 0:
            raise ValueError("fps must be positive")

    def label(self) -> str:
        return f"{self.name} · {self.width}×{self.height} · {self.fps:g} fps"


class FrameSource(QObject):
    """Base class for capture sources.

    Subclasses emit ``frame_ready`` with a full-resolution QImage for every
    frame, and ``signal_lost`` with a plain-words reason when frames stop.
    """

    frame_ready = Signal(QImage)
    signal_lost = Signal(str)

    def info(self) -> SourceInfo:
        raise NotImplementedError

    def start(self) -> None:
        raise NotImplementedError

    def stop(self) -> None:
        raise NotImplementedError

    def is_running(self) -> bool:
        raise NotImplementedError
