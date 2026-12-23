import json

from PySide6.QtCore import QSize

from catchscope import store
from catchscope.capture.demo_scope import demo_image
from catchscope.capture.recorder import VideoRecorder
from catchscope.export import Include, plan_export
from catchscope.model import AppState, Mark
from catchscope.organs import PROCEDURES
from catchscope.ui.main_window import MainWindow


def picture():
    return demo_image(PROCEDURES["egd"].sites[0].look, 240)


def filled_case(state):
    case = state.new_patient()
    case.name, case.number, case.age_sex = "Test Person", "T-1", "50, male"
    case.consultant, case.reason = "Dr Test", "Checking the app"
    shot = state.add_shot(picture())
    shot.star, shot.note = True, "A note"
    shot.marks.append(Mark("arrow", 40, 50))
    state.add_shot(picture())
    case.tap_finding(*[(g, o[1]) for g, o in case.procedure.groups][0])
    case.conclusion = "All well"
    state.sign()
    return case


def test_nothing_is_written_for_samples_or_an_empty_new_patient(qapp, tmp_path):
    state = AppState()
    state.open_case(state.cases[0])
    assert not state.save()
    state.new_patient()
    assert not state.save()
    assert not (tmp_path / "data" / "cases").exists()


def test_a_case_comes_back_whole_after_the_app_is_closed(qapp):
    first = AppState(with_samples=False)
    case = filled_case(first)

    second = AppState(with_samples=False)
    assert len(second.cases) == 1
    back = second.cases[0]
    assert store.case_to_dict(back) == store.case_to_dict(case)
    assert (back.name, back.number, back.signed) == ("Test Person", "T-1", True)
    assert back.shots[0].image.size() == case.shots[0].image.size()
    assert back.shots[0].marks == [Mark("arrow", 40, 50)]
    assert back.folder == case.folder
    assert back in second.today()


def test_changing_the_hospital_number_does_not_move_the_folder(qapp):
    state = AppState(with_samples=False)
    case = filled_case(state)
    before = case.folder
    case.number = "T-2"
    assert state.save()
    assert case.folder == before
    assert AppState(with_samples=False).cases[0].number == "T-2"


def test_saving_only_writes_when_something_changed(qapp):
    state = AppState(with_samples=False)
    filled_case(state)
    assert not state.save()
    state.case.conclusion = "Changed"
    assert state.save()
    assert not state.save()


def test_switching_patients_saves_the_one_being_left(qapp):
    state = AppState(with_samples=False)
    one = state.new_patient()
    one.name, one.number = "First Person", "T-1"
    state.new_patient()
    assert [c.name for c in AppState(with_samples=False).cases] == ["First Person"]


def test_a_damaged_case_file_is_reported_and_the_rest_still_load(qapp):
    state = AppState(with_samples=False)
    good = filled_case(state)
    bad = good.folder.parent / "2026-01-01 broken"
    bad.mkdir()
    (bad / store.FILE).write_text("{ not json", encoding="utf-8")
    again = AppState(with_samples=False)
    assert [c.id for c in again.cases] == [good.id]
    assert again.unread == ["2026-01-01 broken"]
    assert (bad / store.FILE).exists()


def test_a_missing_picture_is_left_out_without_losing_the_case(qapp):
    state = AppState(with_samples=False)
    case = filled_case(state)
    case.shots[1].path.unlink()
    back = AppState(with_samples=False).cases[0]
    assert len(back.shots) == 1 and back.name == "Test Person"


def test_the_case_file_is_plain_readable_json(qapp):
    state = AppState(with_samples=False)
    case = filled_case(state)
    data = json.loads((case.folder / store.FILE).read_text(encoding="utf-8"))
    assert data["version"] == 1 and data["name"] == "Test Person"


def test_recorder_writes_a_video_file(qapp, qtbot, tmp_path):
    recorder = VideoRecorder()
    out = tmp_path / "clips" / "test.mkv"
    recorder.start(out, QSize(240, 200), 25)
    frame = picture()
    for _ in range(20):
        recorder.add_frame(frame)
        qtbot.wait(40)
    seconds = recorder.stop()
    assert not recorder.recording
    assert seconds > 0.5
    assert recorder.frames > 0
    assert out.stat().st_size > 1000
    assert out.read_bytes()[:4] == b"\x1a\x45\xdf\xa3"  # the Matroska signature


def test_record_button_keeps_a_video_with_the_case_and_copies_it(qtbot, tmp_path):
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    case = window.state.new_patient()
    case.name, case.number = "Test Person", "T-1"
    window.go("capture")
    capture = window.screens["capture"]
    qtbot.waitUntil(lambda: window.preview.frame is not None, timeout=3000)
    capture.record.click()
    assert capture.recorder.recording
    assert capture.record.text() == "Stop"
    assert window.preview.recording_text.startswith("REC")
    qtbot.wait(900)
    window.go("review")  # leaving the camera stops and keeps the recording
    assert not capture.recorder.recording
    assert len(case.clips) == 1
    clip = case.clips[0]
    assert clip.path.parent == case.folder and clip.path.stat().st_size > 1000
    assert capture.record.text() == "Record"

    out = tmp_path / "pen drive"
    out.mkdir()
    target, steps = plan_export(case, out, Include(report=False, pictures=False))
    for _name, step in steps:
        step()
    assert (target / "videos" / "video 01.mkv").stat().st_size == clip.path.stat().st_size
    assert "videos/video 01.mkv" in (target / "index.html").read_text(encoding="utf-8")
    window.close()

    assert len(AppState(with_samples=False).cases[0].clips) == 1


def test_words_typed_in_the_window_survive_a_restart(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    window.state.new_patient()
    window.go("patient")
    window.screens["patient"].name.setText("Typed Person")
    window.screens["patient"].number.setText("T-9")
    window.close()

    again = MainWindow()
    qtbot.addWidget(again)
    names = [c.name for c in again.state.today() if not c.sample]
    assert names == ["Typed Person"]
    again.close()
