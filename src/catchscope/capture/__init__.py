"""Capture sources. Every source implements :class:`FrameSource`."""

from catchscope.capture.source import FrameSource, SourceInfo
from catchscope.capture.virtual_camera import VirtualCamera

__all__ = ["FrameSource", "SourceInfo", "VirtualCamera"]
