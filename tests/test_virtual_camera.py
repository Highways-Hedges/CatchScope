import pytest
from PySide6.QtGui import QColor

from catchscope.capture import SourceInfo, VirtualCamera


def test_source_info_refuses_bad_sizes():
    with pytest.raises(ValueError):
        SourceInfo("x", -1, 720, 30)
    with pytest.raises(ValueError):
        SourceInfo("x", 1280, 720, -1)


def test_source_info_label():
    assert SourceInfo("Card", 1920, 1080, 29.97).label() == "Card · 1920 x 1080, 29.97 fps"


def test_frame_has_the_asked_size(qapp):
    camera = VirtualCamera(width=640, height=360, fps=25)
    frame = camera.render_frame(0)
    assert (frame.width(), frame.height()) == (640, 360)
    assert camera.info().fps == 25


def test_same_index_gives_same_picture(qapp):
    camera = VirtualCamera(width=320, height=180)
    assert camera.render_frame(7) == camera.render_frame(7)
    assert camera.render_frame(7) != camera.render_frame(8)


def test_marker_moves_across_the_picture(qapp):
    camera = VirtualCamera(width=640, height=360, fps=30)
    white = QColor("white").rgb()
    assert camera.render_frame(0).pixel(1, 10) == white
    assert camera.render_frame(30).pixel(1, 10) != white


def test_negative_index_is_refused(qapp):
    with pytest.raises(ValueError):
        VirtualCamera().render_frame(-1)


def test_tiny_picture_still_renders(qapp):
    frame = VirtualCamera(width=16, height=16, fps=1).render_frame(3)
    assert not frame.isNull()


def test_running_camera_sends_frames(qtbot):
    camera = VirtualCamera(width=160, height=90, fps=50)
    got = []
    camera.frame_ready.connect(got.append)
    with qtbot.waitSignal(camera.frame_ready, timeout=2000):
        camera.start()
    assert camera.is_running()
    qtbot.waitUntil(lambda: len(got) >= 3, timeout=2000)
    camera.stop()
    assert not camera.is_running()
    assert camera.frames_sent == len(got)
