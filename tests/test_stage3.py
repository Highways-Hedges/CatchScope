from datetime import date
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QColor, QImage
from PySide6.QtNetwork import QTcpSocket

from catchscope import report, stream
from catchscope.capture import voice
from catchscope.export import Include, plan_export
from catchscope.model import AppState
from catchscope.ui.main_window import MainWindow


def flat(colour="#336699", w=240, h=200) -> QImage:
    image = QImage(w, h, QImage.Format.Format_RGB32)
    image.fill(QColor(colour))
    return image


def open_case(qtbot, number="T-1"):
    w = MainWindow()
    qtbot.addWidget(w)
    w.show()
    case = w.state.new_patient()
    case.name, case.number = "Test Person", number
    return w, case


# ------------------------------------------------------------------ reports


def test_report_settings_change_every_report(qtbot, tmp_path):
    w, case = open_case(qtbot)
    for _ in range(3):
        w.state.add_shot(flat()).star = True
    case.reason = "Checking"
    w.go("settings")
    s = w.screens["settings"]
    s.hospital.setText("Hill View Hospital")
    s.address.setText("1 Ridge Road, 0177 000000")
    s.footer.setText("Bring this report to your next visit.")
    s.per_row[2].click()
    html = report.report_html(case)
    assert "Hill View Hospital" in html and "1 Ridge Road" in html
    assert "Bring this report" in html and 'width="236"' in html and "Checking" in html
    s.rep_switches["show_pictures"].click()
    s.rep_switches["show_reason"].click()
    html = report.report_html(case)
    assert "<img" not in html and "Checking" not in html
    w.close()

    again = MainWindow()
    qtbot.addWidget(again)
    assert again.screens["settings"].hospital.text() == "Hill View Hospital"
    assert report.load_setup().per_row == 2
    again.close()


def test_a_logo_goes_into_the_heading_and_can_be_removed(qtbot, tmp_path):
    w, case = open_case(qtbot)
    big = tmp_path / "logo.png"
    flat("#cc0000", 1600, 800).save(str(big))
    s = w.screens["settings"]
    s.set_logo(big)
    kept = report.load_logo()
    assert kept is not None and kept.width() == 600 and kept.height() == 300
    assert 'src="logo:hospital" width="108" height="54"' in report.report_html(case, logo=kept)
    assert report.write_pdf(case, tmp_path / "r.pdf").stat().st_size > 1000
    bad = tmp_path / "bad.png"
    bad.write_text("no")
    s.set_logo(bad)
    assert "not a picture" in w.toast_label.text()
    s._remove_logo()
    assert report.load_logo() is None
    w.close()


def test_bad_saved_report_settings_fall_back():
    assert report.ReportSetup.from_dict({"per_row": 9}).per_row == 4
    assert report.ReportSetup.from_dict("x").hospital == "Your hospital name"


# ------------------------------------------------------------------ compare visits


def test_visits_of_the_same_patient_are_compared(qtbot):
    w, old = open_case(qtbot, "H-77")
    w.state.add_shot(flat("#aa0000"))
    old.day = date(2026, 6, 1)
    old.conclusion = "Small ulcer"
    w.state.sign()
    w.state.new_patient()
    w.state.case.name, w.state.case.number = "Someone Else", "H-99"
    new = w.state.new_patient()
    new.name, new.number = "Test Person", " h-77 "
    w.state.add_shot(flat("#00aa00"))
    assert w.state.other_visits(new) == [old]
    w.go("review")
    review = w.screens["review"]
    review.compare()
    box = review.comparison
    assert box is not None and box.choice.count() == 1
    assert "01 Jun 2026" in box.choice.itemText(0)
    assert "Small ulcer" in box.right.words.text()
    assert box.left.shot is new.shots[0] and box.right.shot is old.shots[0]
    box.close()
    w.state.open_case(next(c for c in w.state.cases if c.number == "H-99"))
    review.compare()
    assert "No other visit" in w.toast_label.text()
    w.close()


# ------------------------------------------------------------------ spoken notes


class FakeVoice:
    def __init__(self):
        self.recording, self.path = False, None

    def elapsed(self):
        return 7.0

    def start(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"RIFF" + b"\0" * 100)
        self.recording, self.path = True, path

    def stop(self):
        self.recording = False
        return 7.4


def test_without_a_microphone_it_says_so(qtbot, monkeypatch):
    monkeypatch.setattr(voice, "microphones", lambda: [])
    w, case = open_case(qtbot)
    w.go("report")
    w.screens["report"].toggle_voice()
    assert "No microphone" in w.toast_label.text() and case.voice == []
    w.close()


def test_a_spoken_note_is_kept_with_the_case_and_copied(qtbot, monkeypatch, tmp_path):
    monkeypatch.setattr(voice, "microphones", lambda: ["Test microphone"])
    w, case = open_case(qtbot)
    w.go("report")
    rep = w.screens["report"]
    rep.voice = FakeVoice()
    rep.toggle_voice()
    assert rep.voice_button.text() == "Stop, 0:07"
    w.go("share")  # leaving the report stops and keeps the note
    assert len(case.voice) == 1 and case.voice[0].path.parent == case.folder
    assert "with 1 spoken note" in w.screens["share"].details["report"].text()
    target, steps = plan_export(case, tmp_path, Include(pictures=False, viewer=False))
    for _n, step in steps:
        step()
    assert (target / "spoken notes" / "spoken note 01.wav").exists()
    w.close()
    assert len(AppState(with_samples=False).cases[0].voice) == 1


def test_the_real_microphone_list_can_be_read(qapp):
    assert isinstance(voice.microphones(), list)


# ------------------------------------------------------------------ second screen


def fetch(qtbot, port: int, path: str, want: bytes, timeout=4000) -> bytes:
    sock = QTcpSocket()
    sock.connectToHost("127.0.0.1", port)
    qtbot.waitUntil(lambda: sock.state() == QTcpSocket.SocketState.ConnectedState, timeout=timeout)
    sock.write(f"GET {path} HTTP/1.1\r\nHost: x\r\n\r\n".encode())
    got = bytearray()

    def enough():
        got.extend(bytes(sock.readAll()))
        return want in got

    qtbot.waitUntil(enough, timeout=timeout)
    return bytes(got), sock


def test_second_screen_shows_the_picture_only_with_the_code(qtbot):
    screen = stream.SecondScreen()
    address = screen.start(0)
    port = QUrl(address).port()
    assert len(screen.code) == 6 and address.endswith("/" + screen.code)

    wrong, s1 = fetch(qtbot, port, "/000000x", b"Nothing here")
    assert b"404" in wrong
    page, s2 = fetch(qtbot, port, f"/{screen.code}", b"</html>")
    assert b"200 OK" in page and f"/{screen.code}/live".encode() in page

    head, viewer = fetch(qtbot, port, f"/{screen.code}/live", b"multipart/x-mixed-replace")
    qtbot.waitUntil(lambda: screen.viewers == 1, timeout=3000)
    screen.push(flat("#ff0000", 1920, 1080))
    got = bytearray()

    def has_picture():
        got.extend(bytes(viewer.readAll()))
        return b"\xff\xd8" in got and b"\xff\xd9" in got

    qtbot.waitUntil(has_picture, timeout=4000)
    jpeg = bytes(got[got.index(b"\xff\xd8") : got.rindex(b"\xff\xd9") + 2])
    image = QImage.fromData(jpeg)
    assert image.width() == stream.MAX_WIDTH and image.pixelColor(10, 10).red() > 200

    screen.stop()
    assert not screen.running and screen.viewers == 0 and screen.code == ""


def test_second_screen_is_off_by_default_and_ends_with_the_case(qtbot):
    w, case = open_case(qtbot)
    w.go("capture")
    capture = w.screens["capture"]
    assert not capture.second.running and not capture.second_button.isChecked()
    capture.second_button.click()
    assert capture.second.running
    assert "Second screen is on" in w.preview.source_text
    assert capture.second.code in capture.second_note.text()
    w.go("review")
    assert not capture.second.running and not capture.second_button.isChecked()
    w.close()


def test_the_pdf_is_laid_out_at_reading_size(qtbot, tmp_path):
    # At the PDF writer's own 1200 dots an inch the words came out a twelfth of their size.
    w, case = open_case(qtbot)
    path = report.write_pdf(case, tmp_path / "r.pdf")
    data = path.read_bytes()
    assert b"/MediaBox [0 0 595" in data or b"/MediaBox [0 0 596" in data
    assert report.PDF_DOTS_PER_INCH == 96
    w.close()
