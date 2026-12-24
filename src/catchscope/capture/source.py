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
    """What a source is delivering right now. Zero means not known yet."""

    name: str
    width: int
    height: int
    fps: float

    def __post_init__(self) -> None:
        # Zero means "not known yet": a real card only says once it is sending.
        if self.width < 0 or self.height < 0:
            raise ValueError("width and height cannot be negative")
        if self.fps < 0:
            raise ValueError("fps cannot be negative")

    def label(self) -> str:
        return f"{self.name} · {self.detail()}"

    def detail(self) -> str:
        """Picture size and speed, or a plain note while they are not known yet."""
        if self.width <= 0 or self.height <= 0:
            return "no picture yet"
        speed = f", {self.fps:g} fps" if self.fps > 0 else ""
        return f"{self.width} x {self.height}{speed}"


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
