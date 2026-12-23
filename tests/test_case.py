from PySide6.QtGui import QImage

from catchscope.capture.demo_scope import demo_image
from catchscope.export import Include, plan_export
from catchscope.model import DONE, REPORT_DUE, WAITING, AppState, Case
from catchscope.organs import PROCEDURES
from catchscope.report import report_html, write_pdf


def picture() -> QImage:
    return demo_image(PROCEDURES["egd"].sites[0].look, 240)


def new_case(state: AppState) -> Case:
    case = state.new_patient()
    case.name, case.number, case.age_sex = "Test Person", "T-1", "50, male"
    return case


def test_every_procedure_has_views_and_findings():
    assert set(PROCEDURES) == {"egd", "colo", "bron", "lap"}
    for proc in PROCEDURES.values():
        assert len(proc.sites) >= 6
        assert proc.groups


def test_a_case_needs_a_name_and_a_number():
    case = Case()
    assert not case.ready
    case.name = "Test Person"
    assert not case.ready
    case.number = "T-1"
    assert case.ready
    assert case.initials == "TP"


def test_photos_are_saved_at_once_and_fill_the_map_in_order(qapp):
    state = AppState(with_samples=False)
    case = new_case(state)
    assert case.status == WAITING
    first = state.add_shot(picture())
    second = state.add_shot(picture())
    assert first.path.exists() and second.path.exists()
    assert first.path.parent == case.folder
    assert QImage(str(first.path)).size() == picture().size()
    assert (first.site, second.site) == (0, 1)
    assert case.done_sites() == {0, 1}
    assert case.status == REPORT_DUE


def test_a_chosen_view_gets_the_next_photo_then_the_order_carries_on(qapp):
    state = AppState(with_samples=False)
    new_case(state)
    state.site = 4
    assert state.add_shot(picture()).site == 4
    assert state.current_site() == 0


def test_removing_a_photo_keeps_the_file(qapp):
    state = AppState(with_samples=False)
    case = new_case(state)
    shot = state.add_shot(picture())
    state.remove_shot(shot.id)
    assert case.shots == []
    assert shot.path.exists()


def test_tapping_findings_writes_and_removes_sentences():
    case = Case()
    group, options = case.procedure.groups[0]
    case.tap_finding(group, options[1])
    assert case.texts[group]
    case.tap_finding(group, options[1])
    assert case.texts.get(group, "") == ""
    case.all_normal()
    assert all(case.texts[g] for g, _ in case.procedure.groups)


def test_any_change_after_signing_unsigns(qapp):
    state = AppState(with_samples=False)
    case = new_case(state)
    state.add_shot(picture())
    case.all_normal()
    state.sign()
    assert case.signed and case.status == DONE
    state.add_shot(picture())
    assert not case.signed


def test_report_names_the_patient_and_says_when_it_is_a_draft(qapp, tmp_path):
    state = AppState(with_samples=False)
    case = new_case(state)
    state.add_shot(picture()).star = True
    case.all_normal()
    html = report_html(case)
    assert "Test Person" in html and "T-1" in html
    assert "not signed" in html
    pdf = write_pdf(case, tmp_path / "report.pdf")
    assert pdf.read_bytes().startswith(b"%PDF")


def test_names_typed_by_the_user_cannot_break_the_report(qapp):
    case = Case(name="<b>Bold</b> & Co", number="1")
    assert "<b>Bold</b>" not in report_html(case)


def test_export_writes_report_pictures_and_viewer(qapp, tmp_path):
    state = AppState(with_samples=False)
    case = new_case(state)
    state.add_shot(picture())
    state.add_shot(picture())
    target, steps = plan_export(case, tmp_path, Include())
    assert not target.exists()
    for _name, step in steps:
        step()
    assert (target / "report.pdf").read_bytes().startswith(b"%PDF")
    assert len(list((target / "pictures").glob("*.png"))) == 2
    assert "Test Person" in (target / "index.html").read_text(encoding="utf-8")
    again, _ = plan_export(case, tmp_path, Include())
    assert again != target
