import zipfile
from pathlib import Path

from PySide6.QtCore import QSize
from PySide6.QtGui import QColor, QImage

from catchscope.capture.recorder import VideoRecorder
from catchscope.model import AppState
from catchscope.report import write_for_word
from catchscope.ui.main_window import MainWindow
from catchscope.ui.player import Player, clock


def flat(colour="#336699", w=240, h=200) -> QImage:
    image = QImage(w, h, QImage.Format.Format_RGB32)
    image.fill(QColor(colour))
    return image


def make_video(qtbot, path: Path, frames=25) -> Path:
    recorder = VideoRecorder()
    recorder.start(path, QSize(240, 200), 25)
    for _ in range(frames):
        recorder.add_frame(flat())
        qtbot.wait(40)
    recorder.stop()
    return path


def open_case(qtbot):
    w = MainWindow()
    qtbot.addWidget(w)
    w.show()
    case = w.state.new_patient()
    case.name, case.number = "Test Person", "T-1"
    return w, case


def test_files_from_a_flash_drive_come_into_the_case(qtbot, tmp_path):
    drive = tmp_path / "drive"
    drive.mkdir()
    flat().save(str(drive / "polyp.jpg"))
    flat().save(str(drive / "scar.png"))
    video = make_video(qtbot, drive / "clip.mkv", frames=8)
    (drive / "notes.txt").write_text("not media")
    (drive / "broken.jpg").write_text("not a picture")

    w, case = open_case(qtbot)
    w.go("review")
    review = w.screens["review"]
    review.import_files(sorted(drive.iterdir()))
    assert [s.name for s in case.shots] == ["polyp", "scar"]
    assert all(s.path.parent == case.folder and s.site == -1 for s in case.shots)
    assert case.done_sites() == set()  # imported pictures do not tick the view map
    assert len(case.clips) == 1 and case.clips[0].path.parent == case.folder
    assert case.clips[0].path.stat().st_size == video.stat().st_size
    said = w.toast_label.text()
    assert "2 pictures and 1 video" in said and "broken.jpg" in said and "notes.txt" in said
    assert video.exists() and (drive / "polyp.jpg").exists()  # the drive is not touched
    assert review.videos_host.isVisible()
    w.close()

    back = AppState(with_samples=False).cases[0]
    assert [s.site for s in back.shots] == [-1, -1] and len(back.clips) == 1


def test_a_video_plays_at_a_chosen_speed_and_a_frame_can_be_kept(qtbot, tmp_path):
    w, case = open_case(qtbot)
    path = make_video(qtbot, case.folder / "video 01 test.mkv")
    clip = w.state.add_clip(path, 0.0)
    assert clip.title(1) == "Video 1"
    w.go("review")
    w.screens["review"].play(clip, 1)
    player = w.screens["review"].player
    assert isinstance(player, Player)
    player.set_speed(2.0)
    assert player.speeds[2.0].isChecked() and not player.speeds[1.0].isChecked()
    assert player.player.playbackRate() == 2.0
    qtbot.waitUntil(lambda: player.frame is not None, timeout=5000)
    qtbot.waitUntil(lambda: player.player.duration() > 0, timeout=5000)
    assert clip.seconds > 0.5 and clip.title(1).startswith("Video 1, 0:0")
    player.toggle()
    player.keep_frame()
    assert len(case.shots) == 1
    kept = case.shots[0]
    assert kept.site == -1 and kept.name.startswith("Video 1 at ") and kept.path.exists()
    player.close()
    w.close()


def test_a_missing_video_says_so(qtbot):
    w, case = open_case(qtbot)
    clip = w.state.add_clip(case.folder / "gone.mkv", 3.0)
    w.go("review")
    w.screens["review"].play(clip, 1)
    assert w.screens["review"].player is None
    assert "no longer on this computer" in w.toast_label.text()
    w.close()


def test_clock():
    assert (clock(0), clock(61_000), clock(-5)) == ("0:00", "1:01", "0:00")


def test_the_report_can_be_saved_for_word(qtbot):
    w, case = open_case(qtbot)
    w.state.add_shot(flat()).star = True
    case.all_normal()
    w.go("report")
    path = w.screens["report"].word_copy()
    assert path.parent == case.folder and path.suffix == ".odt"
    with zipfile.ZipFile(path) as z:  # an OpenDocument file is a zip with content.xml
        content = z.read("content.xml").decode("utf-8")
        assert "Test Person" in content
        assert any(n.startswith("Pictures/") for n in z.namelist())
        assert 'svg:width="88.5pt" svg:height="73.5pt"' in content  # not stretched
    w.close()


def test_word_copy_for_a_sample_goes_to_a_temporary_folder(qtbot, tmp_path):
    w = MainWindow()
    qtbot.addWidget(w)
    w.state.open_case(w.state.cases[0])
    path = w.screens["report"].word_copy()
    assert path.exists() and "data" not in path.parts[-3:]
    assert write_for_word(w.state.case, tmp_path / "x" / "r.odt").exists()
    w.close()
