"""X-ray rooms: angiograms in the cath lab and the C-arm in orthopaedic theatre."""

import pytest
from PySide6.QtGui import QColor, QImage

from catchscope import store
from catchscope.capture.demo_scope import demo_image
from catchscope.model import AppState, Case, sample_cases
from catchscope.organs import PROCEDURES, ROOMS, SENTENCES, procedures_in
from catchscope.report import marked_image, report_html
from catchscope.ui.main_window import MainWindow

XRAY = ("cag", "pag", "cer", "ang", "carm")


@pytest.fixture
def window(qtbot):
    w = MainWindow()
    qtbot.addWidget(w)
    w.show()
    yield w
    w.close()


def xray_case(state: AppState, proc: str = "cag") -> Case:
    case = state.new_patient()
    case.name, case.number = "Test Person", "T-1"
    case.set_procedure(proc)
    return case


def test_every_procedure_belongs_to_one_room():
    assert ROOMS == ("Endoscopy", "Cath lab", "Orthopaedic theatre")
    assert [p.key for p in procedures_in("Endoscopy")] == ["egd", "colo", "bron", "lap"]
    assert [p.key for p in procedures_in("Cath lab")] == ["cag", "pag", "cer", "ang"]
    assert [p.key for p in procedures_in("Orthopaedic theatre")] == ["carm"]
    for key in XRAY:
        assert PROCEDURES[key].xray and not PROCEDURES[key].reviewed
    assert not PROCEDURES["egd"].xray


def test_every_report_choice_has_a_sentence_and_every_view_fits_the_drawing():
    for proc in PROCEDURES.values():
        for _, options in proc.groups:
            for option in options:
                assert option in SENTENCES, f"{proc.key}: {option}"
        for site in proc.sites:
            assert 0 < site.x < 260 and 0 < site.y < 380, f"{proc.key}: {site.name}"


def test_the_xray_demo_picture_is_grey(qapp):
    for key in ("cag", "carm"):
        image = demo_image(PROCEDURES[key].sites[0].look, 240)
        for x, y in ((120, 100), (60, 60), (200, 150), (5, 5)):
            c = QColor(image.pixel(x, y))
            assert c.red() == c.green() == c.blue()
    c = QColor(demo_image(PROCEDURES["egd"].sites[0].look, 240).pixel(60, 60))
    assert not c.red() == c.green() == c.blue()


def test_all_normal_fills_only_the_groups_that_offer_normal(qapp):
    case = Case(proc="carm")
    case.all_normal()
    offered = {g for g, options in case.procedure.groups if "Normal" in options}
    assert set(case.finds) == offered


def test_xray_details_are_printed_and_empty_ones_are_left_out(qapp):
    state = AppState(with_samples=False)
    case = xray_case(state)
    labels = [label for _, label, _ in case.procedure.details]
    assert "Screening time" in labels and "Radiation dose" in labels
    assert "Screening time" not in report_html(case)
    case.details["time"] = "6.4 minutes"
    case.details["dose"] = "<412 mGy>"
    html = report_html(case)
    assert "Screening time" in html and "6.4 minutes" in html
    assert "&lt;412 mGy&gt;" in html
    assert "Coronary angiogram report" in html


def test_details_are_saved_and_come_back(qapp):
    state = AppState(with_samples=False)
    case = xray_case(state, "carm")
    case.details["part"] = "Left wrist"
    case.details["nonsense"] = "dropped"
    state.changed.emit()
    again = AppState(with_samples=False)
    assert len(again.cases) == 1
    assert again.cases[0].proc == "carm"
    assert again.cases[0].details == {"part": "Left wrist"}
    assert store.case_to_dict(case)["details"] == {"part": "Left wrist"}


def test_changing_the_procedure_clears_the_details(qapp):
    case = Case(proc="cag")
    case.details["time"] = "5"
    case.set_procedure("egd")
    assert case.details == {}


def test_an_xray_picture_is_printed_whole(qapp):
    """A square X-ray is not cut to the endoscope shape: its corners and edges stay."""
    state = AppState(with_samples=False)
    xray_case(state)
    square = QImage(300, 300, QImage.Format.Format_RGB32)
    square.fill(QColor(200, 200, 200))
    for x in range(300):  # a white line along the very top and bottom
        square.setPixel(x, 0, 0xFFFFFFFF)
        square.setPixel(x, 299, 0xFFFFFFFF)
    shot = state.add_shot(square)
    whole = marked_image(shot, 480, whole=True)
    assert (whole.width(), whole.height()) == (480, 400)
    assert QColor(whole.pixel(240, 0)).red() > 230  # top edge kept
    assert QColor(whole.pixel(240, 399)).red() > 230  # bottom edge kept
    assert QColor(whole.pixel(2, 200)).red() < 10  # black beside the picture
    cut = marked_image(shot, 480)
    assert QColor(cut.pixel(240, 1)).red() < 230  # the old shape loses the edge


def test_the_samples_include_the_xray_rooms(qapp):
    procs = [c.proc for c in sample_cases()]
    assert "cag" in procs and "carm" in procs


# ------------------------------------------------------------------ screens


def test_the_patient_step_shows_one_room_at_a_time(window):
    window.state.new_patient()
    window.go("patient")
    patient = window.screens["patient"]
    assert patient.rooms["Endoscopy"].isChecked()
    assert patient.procs["egd"].isVisibleTo(patient) and not patient.procs["cag"].isVisibleTo(
        patient
    )
    patient.rooms["Cath lab"].click()
    assert window.state.case.proc == "egd"  # looking at a room chooses nothing
    assert patient.procs["cag"].isVisibleTo(patient) and not patient.procs["egd"].isVisibleTo(
        patient
    )
    patient.procs["cag"].click()
    assert window.state.case.proc == "cag"
    patient.rooms["Orthopaedic theatre"].click()
    assert patient.procs["carm"].isVisibleTo(patient)


def test_a_case_opens_on_the_room_of_its_procedure(window):
    first = window.state.new_patient()
    first.set_procedure("carm")
    window.go("patient")
    patient = window.screens["patient"]
    assert patient.rooms["Orthopaedic theatre"].isChecked()
    window.state.new_patient()
    window.go("patient")
    assert patient.rooms["Endoscopy"].isChecked()


def test_the_report_step_takes_the_procedure_record(window):
    case = window.state.new_patient()
    case.name, case.number = "Test Person", "T-1"
    case.set_procedure("carm")
    window.go("report")
    report = window.screens["report"]
    assert set(report.detail_edits) == {"part", "implants", "time", "dose"}
    assert not report.all_normal.isVisibleTo(report)
    report.detail_edits["part"].setText("Left wrist")
    assert case.details["part"] == "Left wrist"
    report.update_preview()
    assert "Left wrist" in report.paper.toPlainText()
    case.set_procedure("egd")
    report.refresh()
    assert report.detail_edits == {}
    assert report.all_normal.isVisibleTo(report)


def test_the_pick_step_shows_an_xray_picture_whole(window):
    case = window.state.new_patient()
    case.name, case.number = "Test Person", "T-1"
    case.set_procedure("cag")
    window.go("capture")
    assert not window.screens["capture"].stage.octagon
    window.state.add_shot(demo_image(PROCEDURES["cag"].sites[0].look, 240))
    window.go("review")
    assert window.screens["review"].canvas.whole
