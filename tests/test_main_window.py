import pytest

import catchscope
from catchscope.capture import VirtualCamera
from catchscope.theme import THEMES
from catchscope.ui.main_window import MainWindow


@pytest.fixture
def window(qtbot):
    w = MainWindow()
    qtbot.addWidget(w)
    w.show()
    yield w
    w.close()


def open_sample(window, index=2):
    window.state.open_case(window.state.cases[index])


def snap(window, times=1):
    for _ in range(times):
        window.source._tick()
        window.screens["capture"].snap()


def test_opens_on_today_in_theatre(window):
    assert window.windowTitle() == f"CatchScope {catchscope.__version__}"
    assert window.screen_name == "today"
    assert window.themes.chosen == "theatre"
    assert not window.header.isVisible()


def test_about_carries_intended_use_and_no_warranty(window):
    text = window.about_text()
    assert catchscope.INTENDED_USE in text
    assert "no warranty" in text


def test_case_steps_need_a_patient(window):
    window.go("capture")
    assert window.screen_name == "today"
    assert window.toast_label.isVisible()


def test_camera_stays_shut_until_name_and_number_are_in(window):
    window.state.new_patient()
    window.go("capture")
    assert window.screen_name == "patient"
    patient = window.screens["patient"]
    assert not patient.open_camera.isEnabled()
    patient.name.setText("Test Person")
    patient.number.setText("T-1")
    assert patient.open_camera.isEnabled()
    assert window.title.text() == "Test Person"
    window.go("capture")
    assert window.screen_name == "capture"


@pytest.mark.parametrize("theme", list(THEMES))
def test_every_screen_opens_in_every_theme(window, theme):
    window.themes.choose(theme)
    open_sample(window, 1)
    for name in window.screens:
        window.go(name)
        assert window.screen_name == name
        assert not window.grab().isNull()


def test_camera_runs_only_on_the_capture_screen(window, qtbot):
    open_sample(window)
    window.go("capture")
    assert window.source.is_running()
    qtbot.waitUntil(lambda: window.preview.frame is not None, timeout=3000)
    window.go("review")
    assert not window.source.is_running()


def test_space_or_shutter_saves_a_photo_and_fills_the_map(window):
    case = window.state.new_patient()
    case.name, case.number = "Test Person", "T-1"
    window.go("capture")
    capture = window.screens["capture"]
    snap(window, 3)
    assert len(case.shots) == 3
    assert all(s.path.exists() for s in case.shots)
    assert capture.count.text() == f"3 of {len(case.procedure.sites)}"
    assert capture.site_name.text() == case.procedure.sites[3].name


def test_no_photo_without_a_picture(window):
    case = window.state.new_patient()
    case.name, case.number = "Test Person", "T-1"
    window.go("capture")
    window.preview.frame = None
    window.screens["capture"].snap()
    assert case.shots == []
    assert "no picture" in window.toast_label.text()


def test_signal_loss_clears_the_picture_and_says_why(window):
    open_sample(window)
    window.go("capture")
    window.source._tick()
    window.source.signal_lost.emit("cable unplugged")
    assert window.preview.frame is None
    assert "cable unplugged" in window.preview.message


def test_a_different_source_can_be_used(window, qtbot):
    camera = VirtualCamera(width=160, height=90, fps=50)
    window.set_source(camera)
    open_sample(window)
    window.go("capture")
    qtbot.waitUntil(lambda: window.preview.frame is not None, timeout=3000)
    assert window.preview.frame.width() == 160
    window.close()
    assert not camera.is_running()


def test_procedure_is_locked_once_there_are_pictures(window):
    case = window.state.new_patient()
    case.name, case.number = "Test Person", "T-1"
    window.go("capture")
    snap(window)
    window.go("patient")
    window.screens["patient"].procs["colo"].click()
    assert case.proc == "egd"


def test_marks_and_stars_on_the_pick_screen(window):
    case = window.state.new_patient()
    case.name, case.number = "Test Person", "T-1"
    window.go("capture")
    snap(window, 2)
    window.go("review")
    review = window.screens["review"]
    review._star_each()
    assert review.chosen.text() == "2 chosen for the report"
    review._place(40, 50)
    assert len(review.selected().marks) == 1
    review._undo()
    assert review.selected().marks == []


def test_report_cannot_be_signed_empty_then_signs_and_saves_a_pdf(window):
    case = window.state.new_patient()
    case.name, case.number = "Test Person", "T-1"
    window.go("capture")
    snap(window)
    window.go("report")
    report = window.screens["report"]
    report.sign.click()
    assert not case.signed
    report._all_normal()
    report.sign.click()
    assert case.signed
    assert (case.folder / "report.pdf").exists()
    assert report.hand.isVisible() and not report.sign.isVisible()
    report.conclusion.setPlainText("Changed after signing")
    assert not case.signed


def test_hand_over_copies_to_a_folder(window, tmp_path):
    case = window.state.new_patient()
    case.name, case.number = "Test Person", "T-1"
    window.go("capture")
    snap(window, 2)
    window.go("share")
    share = window.screens["share"]
    out = tmp_path / "pen drive"
    out.mkdir()
    share.export_to(out)
    assert share.progress == 100
    made = next(out.iterdir())
    assert (made / "report.pdf").exists()
    assert len(list((made / "pictures").glob("*.png"))) == 2
    assert (made / "index.html").exists()


def test_parts_that_are_not_built_say_so_and_cannot_be_started(window):
    open_sample(window)
    window.go("capture")
    assert not window.screens["capture"].record.isEnabled()
    window.go("share")
    share = window.screens["share"]
    for key in ("disc", "hms"):
        share.cards[key].click()
        assert not share.go.isEnabled()
        assert "not built yet" in share.sub.text()
    assert not share.switches["videos"].isEnabled()


def test_dimming_switches_to_theatre_during_capture(window):
    window.themes.choose("daylight")
    window.themes.set_dim_while_capturing(True)
    open_sample(window)
    window.go("capture")
    assert window.themes.shown == "theatre"
    window.go("review")
    assert window.themes.shown == "daylight"
