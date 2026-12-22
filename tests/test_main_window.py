from PySide6.QtGui import QImage

import catchscope
from catchscope.capture import VirtualCamera
from catchscope.ui.main_window import MainWindow


def test_title_and_status_without_a_source(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)
    assert window.windowTitle() == f"CatchScope {catchscope.__version__}"
    assert window.source_label.text() == "No video source"
    assert window.patient_label.text() == "No patient selected"
    assert not window.preview.has_frame()


def test_about_carries_intended_use_and_no_warranty(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)
    text = window.about_text()
    assert catchscope.INTENDED_USE in text
    assert "no warranty" in text


def test_frames_reach_the_preview(qtbot):
    camera = VirtualCamera(width=160, height=90, fps=50)
    window = MainWindow(camera)
    qtbot.addWidget(window)
    window.show()
    assert "160×90" in window.source_label.text()
    with qtbot.waitSignal(camera.frame_ready, timeout=2000):
        camera.start()
    assert window.preview.has_frame()
    window.close()
    assert not camera.is_running()


def test_signal_loss_clears_the_picture_and_says_why(qtbot):
    camera = VirtualCamera(width=160, height=90)
    window = MainWindow(camera)
    qtbot.addWidget(window)
    camera.frame_ready.emit(camera.render_frame(0))
    assert window.preview.has_frame()
    camera.signal_lost.emit("cable unplugged")
    assert not window.preview.has_frame()
    assert window.source_label.text() == "Video signal lost: cable unplugged"


def test_empty_frame_is_ignored(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)
    window.preview.show_frame(QImage())
    assert not window.preview.has_frame()


def test_changing_source_stops_the_old_one(qtbot):
    first = VirtualCamera(width=160, height=90, fps=50)
    window = MainWindow(first)
    qtbot.addWidget(window)
    first.start()
    second = VirtualCamera(width=320, height=180)
    window.set_source(second)
    assert not first.is_running()
    assert "320×180" in window.source_label.text()
    first.frame_ready.emit(first.render_frame(0))
    assert not window.preview.has_frame()
