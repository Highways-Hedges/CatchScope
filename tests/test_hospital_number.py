import pytest

from catchscope import hospital_number as hn
from catchscope.hospital_number import NumberFormat
from catchscope.ui.main_window import MainWindow


@pytest.mark.parametrize(
    ("fmt", "good", "bad"),
    [
        (
            NumberFormat(hn.DIGITS, digits=6),
            ["123456"],
            ["12345", "1234567", "12345A", "１２３４５６"],
        ),
        (NumberFormat(hn.DIGITS, digits=8), ["12345678"], ["123456"]),
        (NumberFormat(hn.LETTERS, 2, 5), ["AB12345"], ["A12345", "AB1234", "1234567", "AB-12345"]),
        (NumberFormat(hn.GILEAD, digits=5, prefix="HV"), ["HV-00042"], ["MRD-00042", "HV00042"]),
        (NumberFormat(), ["H-20411", "7"], ["", "  "]),
    ],
)
def test_what_each_format_accepts(fmt, good, bad):
    assert all(fmt.fits(n) for n in good)
    assert not any(fmt.fits(n) for n in bad)
    if fmt.kind != hn.ANY:
        assert fmt.fits(fmt.example)


def test_tidying_never_changes_whose_number_it_is():
    assert NumberFormat(hn.LETTERS, 2, 5).tidy(" ab 12345 ") == "AB12345"
    gilead = NumberFormat(hn.GILEAD, digits=5, prefix="HV")
    assert gilead.tidy("42") == "HV-00042"
    assert gilead.tidy("hv42") == "HV-00042"
    assert gilead.tidy("123456") == "123456"  # too long: left for the user to correct
    assert NumberFormat(hn.DIGITS, digits=6).tidy("42") == "42"  # no zeros are made up here
    assert NumberFormat().tidy("h-20 411") == "h-20 411"


def test_the_format_is_chosen_in_settings_and_checked_for_new_patients(qtbot):
    w = MainWindow()
    qtbot.addWidget(w)
    w.show()
    old = w.state.new_patient()
    old.name, old.number = "Earlier Person", "OLD/7"
    old.started = True

    w.go("settings")
    s = w.screens["settings"]
    s.num_kinds[hn.LETTERS].click()
    assert "AB12345" in s.num_rule.text()
    s.num_counts["digits"].setCurrentIndex(3)
    s.num_counts["digits"].activated.emit(3)
    assert hn.load_format() == NumberFormat(hn.LETTERS, 2, 4)

    w.state.new_patient()
    w.go("patient")
    p = w.screens["patient"]
    p.name.setText("Test Person")
    p.number.setText("99")
    assert not p.open_camera.isEnabled()
    assert "AB1234" in p.number_note.text() and p.number_note.isVisible()
    w.go("capture")
    assert w.screen_name == "patient" and "AB1234" in w.toast_label.text()
    p.number.setText("ab1234")
    assert p.open_camera.isEnabled() and not p.number_note.isVisible()
    p.open_camera.click()
    assert w.screen_name == "capture" and w.state.case.number == "AB1234"

    w.state.open_case(old)  # begun under another format: still opens, and is not rewritten
    w.go("patient")
    assert w.screens["patient"].open_camera.isEnabled()
    w.go("capture")
    assert w.screen_name == "capture" and old.number == "OLD/7"
    w.close()


def test_gilead_numbers_start_with_the_hospitals_letters(qtbot):
    w = MainWindow()
    qtbot.addWidget(w)
    s = w.screens["settings"]
    s.num_kinds[hn.GILEAD].click()
    assert "MRD-00001" in s.num_rule.text()
    s.num_prefix.setText("")
    from PySide6.QtTest import QTest

    QTest.keyClicks(s.num_prefix, "h-v")
    assert s.num_prefix.text() == "HV" and "HV-00001" in s.num_rule.text()
    w.close()


def test_damaged_format_settings_fall_back():
    assert NumberFormat.from_dict({"kind": "?", "digits": 99, "letters": True}) == NumberFormat()
    assert NumberFormat.from_dict("x") == NumberFormat()
