from PySide6.QtGui import QColor, QImage

from catchscope import picture
from catchscope.picture import PictureSetup
from catchscope.ui.main_window import MainWindow


def quarters() -> QImage:
    """Left half red, right half blue; top-left pixel white."""
    image = QImage(80, 60, QImage.Format.Format_RGB32)
    image.fill(QColor("#ff0000"))
    for x in range(40, 80):
        for y in range(60):
            image.setPixelColor(x, y, QColor("#0000ff"))
    image.setPixelColor(0, 0, QColor("#ffffff"))
    return image


def colour(image, x, y):
    return image.pixelColor(x, y).name()


def test_a_plain_set_up_leaves_the_picture_alone():
    image = quarters()
    assert PictureSetup().plain
    assert PictureSetup().apply(image) is image
    assert PictureSetup().summary() == ""


def test_flips():
    image = quarters()
    side = PictureSetup(flip_h=True).apply(image)
    assert (colour(side, 5, 30), colour(side, 75, 30)) == ("#0000ff", "#ff0000")
    assert colour(side, 79, 0) == "#ffffff"
    down = PictureSetup(flip_v=True).apply(image)
    assert colour(down, 0, 59) == "#ffffff"
    assert colour(image, 0, 0) == "#ffffff"  # the original is not touched


def test_grey_and_invert():
    image = quarters()
    grey = PictureSetup(grey=True).apply(image).pixelColor(5, 30)
    assert grey.red() == grey.green() == grey.blue()
    assert colour(PictureSetup(invert=True).apply(image), 5, 30) == "#00ffff"


def test_zoom_keeps_the_size_and_shows_the_middle():
    image = QImage(80, 60, QImage.Format.Format_RGB32)
    image.fill(QColor("#000000"))
    for x in range(30, 50):
        for y in range(20, 40):
            image.setPixelColor(x, y, QColor("#ffffff"))
    out = PictureSetup(zoom=4.0).apply(image)
    assert out.size() == image.size()
    assert colour(out, 2, 2) == "#ffffff"  # the white middle now fills the picture
    assert PictureSetup(zoom=99).zoom == picture.MAX_ZOOM
    assert PictureSetup(zoom=0.2).zoom == 1.0


def test_text_is_written_near_the_bottom(qapp):
    image = QImage(320, 240, QImage.Format.Format_RGB32)
    image.fill(QColor("#203040"))
    out = PictureSetup(text="Room 2").apply(image)
    changed = [
        y for y in range(240) if any(out.pixel(x, y) != image.pixel(x, y) for x in range(320))
    ]
    assert changed and min(changed) > 180
    assert len(PictureSetup(text="x" * 500).text) == picture.MAX_TEXT


def test_summary_names_what_is_on():
    s = PictureSetup(flip_h=True, grey=True, zoom=2).summary()
    assert s == "Flipped sideways, grey, zoom 2.0x"


def test_bad_saved_values_fall_back_to_plain():
    assert PictureSetup.from_dict(None).plain
    assert PictureSetup.from_dict({"zoom": "wide"}).plain
    assert PictureSetup.from_dict({"flip_h": True, "extra": 1}).flip_h


def test_profiles_are_saved_replaced_and_deleted(qapp):
    picture.save_profile("  Olympus   room 1 ", PictureSetup(flip_h=True), ("id1", "Card"))
    picture.save_profile("Bronchoscope", PictureSetup(grey=True), None)
    picture.save_profile("olympus room 1", PictureSetup(zoom=2), None)
    profiles = picture.load_profiles()
    assert [p.name for p in profiles] == ["Bronchoscope", "olympus room 1"]
    assert profiles[1].picture.zoom == 2 and profiles[1].source is None
    picture.delete_profile("Bronchoscope")
    assert [p.name for p in picture.load_profiles()] == ["olympus room 1"]
    try:
        picture.save_profile("   ", PictureSetup(), None)
    except ValueError:
        pass
    else:
        raise AssertionError("an empty name was accepted")


def capture_window(qtbot):
    w = MainWindow()
    qtbot.addWidget(w)
    w.show()
    case = w.state.new_patient()
    case.name, case.number = "Test Person", "T-1"
    w.go("capture")
    return w, w.screens["capture"], case


def test_photos_are_saved_as_shown(qtbot):
    w, capture, case = capture_window(qtbot)
    w.source._tick()
    capture.snap()
    capture.chips["invert"].click()
    assert capture.setup.invert
    assert "Inverted colours. Saved as shown." in w.preview.source_text
    assert capture.picture_button.text() == "Picture •"
    w.source.stop()
    plain = QImage(case.shots[0].image)
    capture._on_frame(plain)
    capture.snap()
    saved = QImage(str(case.shots[1].path))
    x, y = saved.width() // 2, saved.height() // 2
    before, after = plain.pixelColor(x, y), saved.pixelColor(x, y)
    assert (after.red(), after.green(), after.blue()) == (
        255 - before.red(),
        255 - before.green(),
        255 - before.blue(),
    )
    w.close()


def test_the_set_up_is_remembered_and_reset_clears_it(qtbot):
    w, capture, _ = capture_window(qtbot)
    capture.zoom.setValue(25)
    capture.overlay.setText("Room 2")
    capture.chips["flip_h"].click()
    w.close()

    again, capture2, _ = capture_window(qtbot)
    assert capture2.setup == picture.PictureSetup(flip_h=True, zoom=2.5, text="Room 2")
    assert capture2.chips["flip_h"].isChecked() and capture2.zoom.value() == 25
    capture2.reset_picture()
    assert capture2.setup.plain and not capture2.chips["flip_h"].isChecked()
    assert capture2.picture_button.text() == "Picture"
    again.close()


def test_a_profile_brings_its_set_up_back(qtbot):
    w, capture, _ = capture_window(qtbot)
    capture.chips["grey"].click()
    capture.save_profile("Bronchoscope")
    assert capture.profiles.currentText() == "Bronchoscope"
    capture.reset_picture()
    capture.use_profile("Bronchoscope")
    assert capture.setup.grey
    capture._delete_profile()
    assert picture.load_profiles() == []
    capture.save_profile("  ")
    assert "needs a name" in w.toast_label.text()
    w.close()


def test_full_size_hides_everything_but_the_picture_and_escape_brings_it_back(qtbot):
    w, capture, _ = capture_window(qtbot)
    capture.toggle_full()
    assert w.full_video
    assert not w.rail.isVisible() and not w.header.isVisible()
    assert not capture.bar.isVisible() and not capture.aside.isVisible()
    assert w.preview.isVisible()
    w.source._tick()
    capture.snap()  # photos still work
    capture._leave_full()
    assert not w.full_video
    assert w.rail.isVisible() and w.header.isVisible() and capture.bar.isVisible()
    capture.toggle_full()
    w.go("review")  # leaving the camera always brings the screen back
    assert not w.full_video and w.rail.isVisible()
    w.close()
