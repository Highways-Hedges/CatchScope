import pytest
from PySide6.QtCore import QEvent, QPoint, Qt
from PySide6.QtGui import QKeyEvent, QKeySequence
from PySide6.QtTest import QTest

from catchscope import pedal
from catchscope.capture import VirtualCamera
from catchscope.theme import settings
from catchscope.ui.learn_pedal import LearnPedal
from catchscope.ui.main_window import MainWindow

Key = Qt.Key
# Each system has its own name for a key: "Ctrl+B" on Windows and Linux, "⌘B" on a Mac.
CTRL_B = QKeySequence("Ctrl+B").toString(QKeySequence.SequenceFormat.NativeText)


def key_code(key) -> int:
    return key.value


@pytest.fixture
def capturing(qtbot):
    w = MainWindow(source=VirtualCamera(width=160, height=120, fps=50))
    qtbot.addWidget(w)
    w.show()
    w.activateWindow()
    case = w.state.new_patient()
    case.name, case.number = "Test Person", "T-1"

    def start():
        w.go("capture")
        qtbot.waitUntil(lambda: w.preview.frame is not None, timeout=3000)
        return w, case

    yield start
    w.close()


def press(w, key, mods=Qt.KeyboardModifier.NoModifier):
    QTest.keyClick(w.windowHandle(), key, mods)


def test_a_new_install_takes_a_photo_on_f5(qtbot, capturing):
    w, case = capturing()
    press(w, Key.Key_F5)
    press(w, Key.Key_F5)
    assert len(case.shots) == 2 and not case.clips
    assert "F5" in w.screens["capture"].photo_keys.text()
    press(w, Key.Key_Space)
    assert len(case.shots) == 3
    w.go("review")
    press(w, Key.Key_F5)
    assert len(case.shots) == 3  # only the Capture step listens


def test_a_pedal_set_to_video_starts_and_stops_the_recording(qtbot, capturing):
    pedal.assign(pedal.Pedal(key_code(Key.Key_F5), action=pedal.VIDEO))
    w, case = capturing()
    recorder = w.screens["capture"].recorder
    press(w, Key.Key_F5)
    assert recorder.recording and not case.shots
    qtbot.wait(300)
    press(w, Key.Key_F5)
    assert not recorder.recording and len(case.clips) == 1


def test_a_pedal_that_sends_a_built_in_key_does_what_it_was_told(qtbot, capturing):
    pedal.assign(pedal.Pedal(key_code(Key.Key_R), action=pedal.PHOTO))
    w, case = capturing()
    press(w, Key.Key_R)
    assert len(case.shots) == 1 and not w.screens["capture"].recorder.recording


def test_a_pedal_that_is_an_extra_mouse_button(qtbot, capturing):
    pedal.assign(pedal.Pedal(Qt.MouseButton.MiddleButton.value, pedal.MOUSE))
    w, case = capturing()
    capture = w.screens["capture"]
    for place in (capture.stage, capture.shutter, capture.aside):
        QTest.mouseClick(place, Qt.MouseButton.MiddleButton, pos=QPoint(5, 5))
    assert len(case.shots) == 3


def test_learning_a_pedal_and_choosing_what_it_does(qtbot):
    w = MainWindow()
    qtbot.addWidget(w)
    w.show()
    w.go("settings")
    s = w.screens["settings"]
    s.learn.click()
    box = s.learning
    assert not box.choices[pedal.PHOTO].isVisible()
    QTest.keyClick(box, Key.Key_B, Qt.KeyboardModifier.ControlModifier)
    assert CTRL_B in box.title.text()
    box.choices[pedal.VIDEO].click()
    assert [(p.name, p.action) for p in pedal.load_pedals()] == [
        ("F5", pedal.PHOTO),
        (CTRL_B, pedal.VIDEO),
    ]
    assert len(s.pedal_chips) == 2

    s.pedal_chips[0][pedal.VIDEO].click()  # change what F5 does, without learning again
    qtbot.waitUntil(lambda: s.pedal_chips[0][pedal.VIDEO].isChecked(), timeout=1000)
    assert pedal.load_pedals()[0].action == pedal.VIDEO
    s.pedal_removes[0].click()
    qtbot.waitUntil(lambda: len(s.pedal_chips) == 1, timeout=1000)
    assert [p.name for p in pedal.load_pedals()] == [CTRL_B]
    w.close()


@pytest.mark.parametrize("key", [Key.Key_Space, Key.Key_Return, Key.Key_Tab, Key.Key_PageDown])
def test_keys_that_normally_work_buttons_can_be_learned(qtbot, key):
    box = LearnPedal()
    qtbot.addWidget(box)
    box.show()
    QTest.keyClick(box, key)
    assert box.isVisible() and box.learned.code == key_code(key)
    QTest.keyClick(box, key)  # a second press must not choose an action by itself
    assert box.isVisible()


def test_learning_explains_a_pedal_it_cannot_use(qtbot):
    box = LearnPedal()
    qtbot.addWidget(box)
    box.show()
    QTest.keyPress(box, Key.Key_Control)
    assert box.learned is None and "cannot be used" in box.words.text()
    box._nothing_came()
    assert "not supported yet" in box.words.text()
    QTest.keyClick(box, Key.Key_Escape)
    assert not box.isVisible()


def test_a_keypad_pedal_is_the_same_key_with_or_without_the_keypad_mark(qapp):
    event = QKeyEvent(QEvent.Type.KeyPress, key_code(Key.Key_5), Qt.KeyboardModifier.KeypadModifier)
    assert pedal.from_key(event).name == "5"


def test_damaged_pedal_settings_fall_back():
    settings().setValue("pedal/list", "not json")
    assert [p.name for p in pedal.load_pedals()] == ["F5"]
    settings().setValue("pedal/list", '[{"code": -4}, 7, {"code": 66, "kind":"key","action":"x"}]')
    assert pedal.load_pedals() == []
