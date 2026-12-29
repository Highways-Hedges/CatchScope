import pytest

from catchscope.capture import VirtualCamera, system_camera
from catchscope.capture.demo_scope import DemoScopeCamera
from catchscope.ui.main_window import MainWindow

CARD = ("usb#card-1", "Test Capture Card")


class Bench:
    """Stands in for the computer's list of cameras."""

    def __init__(self):
        self.plugged = []
        self.busy = False
        self.opened = 0

    def list(self):
        return list(self.plugged)

    def open(self, device_id, parent=None):
        if device_id not in dict(self.plugged):
            raise LookupError("That camera is no longer connected")
        if self.busy:
            raise OSError("in use by another program")
        self.opened += 1
        return Card(self, parent)


class Card(VirtualCamera):
    """A card that refuses to start while another program holds it."""

    def __init__(self, bench, parent=None):
        super().__init__(width=160, height=90, fps=50, parent=parent)
        self.bench = bench

    def start(self):
        if self.bench.busy:
            self.signal_lost.emit(system_camera.plain_error("lack of hardware resources"))
        else:
            super().start()


@pytest.fixture
def bench(monkeypatch):
    b = Bench()
    monkeypatch.setattr(system_camera, "list_cameras", b.list)
    monkeypatch.setattr(system_camera, "open_camera", b.open)
    monkeypatch.setattr(system_camera, "watcher", lambda: None)
    return b


def window(qtbot):
    w = MainWindow()
    qtbot.addWidget(w)
    w.show()
    return w


def names(w):
    w.go("settings")
    return [
        b.accessibleName()
        for b in w.screens["settings"].sources_host.children()
        if hasattr(b, "accessibleName") and b.accessibleName()
    ]


def test_a_card_plugged_in_while_the_app_is_open_appears_without_a_restart(qtbot, bench):
    w = window(qtbot)
    assert names(w) == ["Demo picture"]
    bench.plugged.append(CARD)
    w.cameras_changed()  # what the system's "devices changed" notice calls
    assert names(w) == ["Demo picture", "Test Capture Card"]
    w.close()


def test_look_again_finds_a_card(qtbot, bench):
    w = window(qtbot)
    w.go("settings")
    bench.plugged.append(CARD)
    w.screens["settings"].look_again.click()
    assert "Test Capture Card" in names(w)
    assert "1 capture card" in w.toast_label.text()
    w.close()


def test_the_chosen_card_is_remembered_at_the_next_start(qtbot, bench):
    bench.plugged.append(CARD)
    w = window(qtbot)
    w.use_source(CARD[0])
    assert w.source_id == CARD[0]
    w.close()

    again = window(qtbot)
    assert again.source_id == CARD[0]
    assert isinstance(again.source, VirtualCamera)
    again.use_source("demo")
    again.close()
    assert window(qtbot).source_id == "demo"


def test_a_remembered_card_that_is_unplugged_falls_back_then_returns(qtbot, bench):
    bench.plugged.append(CARD)
    w = window(qtbot)
    w.use_source(CARD[0])
    w.close()

    bench.plugged.clear()
    again = window(qtbot)
    assert isinstance(again.source, DemoScopeCamera)
    assert "not connected" in again.toast_label.text()
    assert "Test Capture Card" in names(again)  # still shown, marked as not connected
    bench.plugged.append(("usb#other-port", CARD[1]))  # same card, different USB port
    again.cameras_changed()
    assert again.source_id == "usb#other-port"
    assert isinstance(again.source, VirtualCamera)
    again.close()


def test_a_card_held_by_another_program_is_picked_up_when_it_is_freed(qtbot, bench):
    bench.plugged.append(CARD)
    w = window(qtbot)
    w.use_source(CARD[0])
    w.state.open_case(w.state.cases[2])
    w.go("capture")
    capture = w.screens["capture"]
    qtbot.waitUntil(lambda: w.preview.frame is not None, timeout=3000)

    bench.busy = True
    w.source.stop()
    w.source.signal_lost.emit(
        system_camera.plain_error(
            "Hardware MFT failed to start streaming due to lack of hardware resources."
        )
    )
    assert w.preview.frame is None
    assert "used by another program" in w.preview.message
    assert "tries again by itself" in w.preview.message
    assert capture._retry.isActive()
    capture._try_again()  # still busy: nothing changes, it keeps trying
    assert w.preview.frame is None and capture._retry.isActive()

    bench.busy = False
    capture._try_again()
    qtbot.waitUntil(lambda: w.preview.frame is not None, timeout=3000)
    capture._try_again()
    assert not capture._retry.isActive()
    w.close()


def test_picking_a_card_that_has_gone_says_so(qtbot, bench):
    w = window(qtbot)
    w.use_source("usb#gone")
    assert w.source_id == "demo"
    assert "not connected" in w.toast_label.text()
    w.close()


def test_the_real_camera_list_can_be_read_on_this_system(qapp):
    # No camera is expected on a build machine; the call must simply not fail.
    assert isinstance(system_camera.list_cameras(), list)


def test_errors_from_the_system_are_put_in_plain_words():
    text = system_camera.plain_error(
        "Hardware MFT failed to start streaming due to lack of hardware resources."
    )
    assert "another program" in text and "MFT" not in text
    assert system_camera.plain_error("") == "The capture card stopped sending a picture"
    assert system_camera.plain_error("odd fault 7") == "odd fault 7"


def test_the_size_is_never_guessed():
    from catchscope.capture.source import SourceInfo

    assert SourceInfo("Card", 0, 0, 0).detail() == "no picture yet"
    assert SourceInfo("Card", 720, 576, 25).detail() == "720 x 576, 25 fps"


def test_formats_are_tried_largest_first_and_each_size_once():
    class Size:
        def __init__(self, w, h):
            self.w, self.h = w, h

        def width(self):
            return self.w

        def height(self):
            return self.h

    class Format:
        def __init__(self, w, h, fps):
            self.size, self.fps = Size(w, h), fps

        def resolution(self):
            return self.size

        def maxFrameRate(self):  # noqa: N802 (Qt name)
            return self.fps

    ranked = system_camera.ranked_formats(
        [Format(640, 480, 30), Format(720, 576, 15), Format(720, 576, 25), Format(0, 0, 30)]
    )
    assert [(f.size.w, f.size.h, f.fps) for f in ranked] == [(720, 576, 25), (640, 480, 30)]


class Rate:
    def __init__(self, w, h, fps=25):
        self.w, self.h, self.fps = w, h, fps

    def resolution(self):
        from PySide6.QtCore import QSize

        return QSize(self.w, self.h)

    def maxFrameRate(self):  # noqa: N802 (Qt name)
        return self.fps


def test_a_card_is_first_opened_in_its_own_default_format():
    # Forcing the largest listed size stopped a USB card that worked on its default.
    big, small = Rate(720, 576), Rate(640, 480)
    tries = [system_camera.format_for_try([small, big], n) for n in range(6)]
    assert tries == [None, big, None, small, None, big]
    assert system_camera.format_for_try([], 1) is None


def test_a_card_that_opens_but_sends_nothing_is_reported_and_tried_another_way(qtbot, monkeypatch):
    from PySide6 import QtMultimedia
    from PySide6.QtCore import QObject, Signal

    asked = []

    class Device:
        def id(self):
            return b"usb#silent"

        def description(self):
            return "Silent Card"

        def videoFormats(self):  # noqa: N802
            return [Rate(720, 576)]

    class Camera(QObject):
        errorOccurred = Signal(object, str)  # noqa: N815

        def __init__(self, _device, parent):
            super().__init__(parent)

        def setCameraFormat(self, f):  # noqa: N802
            asked.append((f.w, f.h))

        def start(self):
            pass

        def stop(self):
            pass

    class Session(QObject):
        def setCamera(self, _c):  # noqa: N802
            pass

        def setVideoSink(self, _s):  # noqa: N802
            pass

    class Watcher:
        def videoInputs(self):  # noqa: N802
            return [Device()]

    monkeypatch.setattr(QtMultimedia, "QCamera", Camera)
    monkeypatch.setattr(QtMultimedia, "QMediaCaptureSession", Session)
    monkeypatch.setattr(system_camera, "watcher", Watcher)
    monkeypatch.setattr(system_camera, "FIRST_FRAME_MS", 50)
    system_camera.forget_failures()

    first = system_camera.SystemCamera("usb#silent")
    with qtbot.waitSignal(first.signal_lost, timeout=2000) as told:
        first.start()
    assert "sent no picture" in told.args[0]
    assert asked == []
    first._camera.errorOccurred.emit(None, "late error")  # the same try is not counted twice

    second = system_camera.SystemCamera("usb#silent")
    assert asked == [(720, 576)]
    second.start()
    second.stop()  # leaving the screen is not a fault
    qtbot.wait(120)
    system_camera.SystemCamera("usb#silent")
    assert asked == [(720, 576), (720, 576)]
    system_camera.forget_failures()
