"""DICOM: files and discs from an X-ray machine, and what it sends over the network."""

import numpy as np
import pytest
from pydicom.dataset import Dataset, FileMetaDataset
from pydicom.uid import ExplicitVRLittleEndian, generate_uid
from PySide6.QtGui import QColor

from catchscope import dicom, dicom_receive
from catchscope.model import AppState

XA = "1.2.840.10008.5.1.4.1.1.12.1"  # X-Ray Angiographic Image Storage
DOSE_SR = "1.2.840.10008.5.1.4.1.1.88.67"


def _base(sop_class: str, patient_id: str) -> Dataset:
    ds = Dataset()
    ds.file_meta = FileMetaDataset()
    ds.file_meta.MediaStorageSOPClassUID = sop_class
    ds.file_meta.MediaStorageSOPInstanceUID = generate_uid()
    ds.file_meta.TransferSyntaxUID = ExplicitVRLittleEndian
    ds.SOPClassUID, ds.SOPInstanceUID = sop_class, ds.file_meta.MediaStorageSOPInstanceUID
    ds.PatientName, ds.PatientID = "Person^Test", patient_id
    ds.StudyInstanceUID, ds.SeriesInstanceUID = generate_uid(), generate_uid()
    return ds


def xray(frames: int = 1, patient_id: str = "T-1", mono1: bool = False, bits: int = 8) -> Dataset:
    """A made-up X-ray: dark on the left half, bright on the right, 64 x 48."""
    ds = _base(XA, patient_id)
    ds.Modality, ds.SeriesDescription = "XA", "Left coronary"
    ds.Rows, ds.Columns, ds.SamplesPerPixel = 48, 64, 1
    ds.PhotometricInterpretation = "MONOCHROME1" if mono1 else "MONOCHROME2"
    ds.BitsAllocated = 8 if bits == 8 else 16
    ds.BitsStored = ds.BitsAllocated if bits == 8 else bits
    ds.HighBit, ds.PixelRepresentation = ds.BitsStored - 1, 0
    top = 2**bits - 1
    one = np.zeros((48, 64), dtype=np.uint8 if bits == 8 else np.uint16)
    one[:, 32:] = top * 0.8
    one[:, :32] = top * 0.1
    if frames > 1:
        ds.NumberOfFrames, ds.CineRate = frames, 10
        one = np.stack([one] * frames)
    ds.PixelData = one.tobytes()
    return ds


def dose_report(patient_id: str = "T-1") -> Dataset:
    ds = _base(DOSE_SR, patient_id)
    ds.Modality = "SR"

    def total(code: str, meaning: str, value: str, unit: str) -> Dataset:
        name, units, measured, item = Dataset(), Dataset(), Dataset(), Dataset()
        name.CodeValue, name.CodingSchemeDesignator, name.CodeMeaning = code, "DCM", meaning
        units.CodeValue, units.CodingSchemeDesignator, units.CodeMeaning = unit, "UCUM", unit
        measured.NumericValue, measured.MeasurementUnitsCodeSequence = value, [units]
        item.ValueType, item.ConceptNameCodeSequence = "NUM", [name]
        item.MeasuredValueSequence = [measured]
        return item

    box = Dataset()
    box.ValueType = "CONTAINER"
    box.ContentSequence = [
        total("113722", "Dose Area Product Total", "0.00123", "Gy.m2"),
        total("113725", "Dose (RP) Total", "0.412", "Gy"),
        total("113730", "Total Fluoro Time", "384", "s"),
    ]
    ds.ContentSequence = [box]
    return ds


def save(ds: Dataset, path):
    ds.save_as(path, enforce_file_format=True)
    return path


def cath_case(state: AppState, number: str = "T-1"):
    case = state.new_patient()
    case.name, case.number = "Test Person", number
    case.set_procedure("cag")
    return case


# ------------------------------------------------------------------ reading


def test_a_dicom_file_is_known_by_its_content_not_its_name(tmp_path):
    path = save(xray(), tmp_path / "IM000001")
    other = tmp_path / "notes.dcm"
    other.write_text("not dicom at all" * 20)
    assert dicom.is_dicom(path) and not dicom.is_dicom(other)
    assert not dicom.is_dicom(tmp_path / "missing")
    with pytest.raises(ValueError):
        dicom.read_info(other)


def test_the_heading_gives_the_patient_and_the_run(tmp_path):
    info = dicom.read_info(save(xray(frames=5), tmp_path / "run.dcm"))
    assert (info.patient_name, info.patient_id) == ("Test Person", "T-1")
    assert (info.frames, info.fps, info.modality) == (5, 10.0, "XA")
    assert info.title == "Left coronary" and not info.dose_report


def test_a_picture_keeps_its_size_and_its_greys(tmp_path, qapp):
    (image,) = dicom.read_pictures(save(xray(), tmp_path / "a.dcm"))
    assert (image.width(), image.height()) == (64, 48)
    dark, bright = QColor(image.pixel(5, 5)), QColor(image.pixel(60, 5))
    assert dark.red() == dark.green() == dark.blue()
    assert dark.red() < 40 and bright.red() > 215


def test_a_twelve_bit_picture_uses_the_window_the_machine_stored(tmp_path, qapp):
    ds = xray(bits=12)
    ds.WindowCenter, ds.WindowWidth = 2048, 4096
    (image,) = dicom.read_pictures(save(ds, tmp_path / "a.dcm"))
    assert abs(QColor(image.pixel(5, 5)).red() - 25) <= 3  # a tenth of full brightness
    assert abs(QColor(image.pixel(60, 5)).red() - 204) <= 3  # eight tenths


def test_a_picture_stored_white_for_low_is_turned_the_right_way(tmp_path, qapp):
    (image,) = dicom.read_pictures(save(xray(mono1=True), tmp_path / "a.dcm"))
    assert QColor(image.pixel(5, 5)).red() > 215 and QColor(image.pixel(60, 5)).red() < 40


def test_the_patient_check_ignores_dashes_and_capitals_but_not_blanks():
    assert dicom.same_patient("ssh-00012", "SSH 00012")
    assert not dicom.same_patient("SSH-00012", "SSH-00013")
    assert not dicom.same_patient("", "")


def test_dose_totals_are_copied_with_the_machines_own_units(tmp_path):
    found = dicom.read_dose(save(dose_report(), tmp_path / "dose.dcm"))
    assert found["dose"] == "Dose area product 0.00123 Gy.m2; Reference point dose 0.412 Gy"
    assert found["time"] == "384 s"


def test_compressed_pictures_can_be_read(qapp):
    """Plain, RLE and JPEG 2000 are read back; the JPEG readers are installed."""
    assert dicom.self_check() == ""


# ---------------------------------------------------------------- into a case


def test_a_single_picture_becomes_a_photo_and_the_dicom_file_is_kept(tmp_path, qapp):
    state = AppState(with_samples=False)
    case = cath_case(state)
    source = save(xray(), tmp_path / "IM1")
    pictures, videos, left_out = state.import_files([source, tmp_path / "missing.xyz"])
    assert (pictures, videos, left_out) == (1, 0, ["missing.xyz"])
    shot = case.shots[0]
    assert shot.name == "Left coronary" and shot.site == -1
    assert shot.image.size().width() == 64
    kept = list((case.folder / "dicom").glob("*.dcm"))
    assert len(kept) == 1 and kept[0].read_bytes() == source.read_bytes()


def test_hand_over_takes_the_machines_own_files_along(tmp_path, qapp):
    from catchscope.export import Include, plan_export

    state = AppState(with_samples=False)
    case = cath_case(state)
    source = save(xray(), tmp_path / "IM1")
    state.import_dicom(source)
    (tmp_path / "pen").mkdir()
    target, steps = plan_export(case, tmp_path / "pen", Include())
    for _, step in steps:
        step()
    (copied,) = (target / "dicom").glob("*.dcm")
    assert copied.read_bytes() == source.read_bytes()


def test_a_run_becomes_a_video(tmp_path, qapp):
    state = AppState(with_samples=False)
    case = cath_case(state)
    assert state.import_dicom(save(xray(frames=12), tmp_path / "run.dcm")) == (0, 1)
    clip = case.clips[0]
    assert clip.path.exists() and clip.path.stat().st_size > 0
    assert clip.seconds == pytest.approx(1.2)


def test_a_dose_report_fills_only_the_empty_lines(tmp_path, qapp):
    state = AppState(with_samples=False)
    case = cath_case(state)
    case.details["time"] = "6 minutes, typed"
    assert state.import_dicom(save(dose_report(), tmp_path / "dose.dcm")) == (0, 0)
    assert case.details["time"] == "6 minutes, typed"
    assert case.details["dose"].startswith("Dose area product 0.00123 Gy.m2")
    assert case.details["dose"].endswith("(from the machine)")


def test_a_disc_is_searched_for_every_dicom_file(tmp_path):
    (tmp_path / "DICOM" / "S1").mkdir(parents=True)
    save(xray(), tmp_path / "DICOM" / "S1" / "IM2")
    save(xray(), tmp_path / "DICOM" / "S1" / "IM1")
    (tmp_path / "DICOMDIR").write_bytes(b"\0" * 128 + b"DICM")
    (tmp_path / "README.TXT").write_text("viewer")
    assert [p.name for p in dicom.find_files(tmp_path)] == ["IM1", "IM2"]


# ------------------------------------------------------------- over the network


def send(port: int, *datasets: Dataset, title: str = "CATCHSCOPE") -> list[int]:
    from pynetdicom import AE

    ae = AE(ae_title="CARM")
    ae.add_requested_context(XA, ExplicitVRLittleEndian)
    assoc = ae.associate("127.0.0.1", port, ae_title=title)
    assert assoc.is_established
    try:
        return [assoc.send_c_store(ds).Status for ds in datasets]
    finally:
        assoc.release()


@pytest.fixture
def receiver(qapp):
    r = dicom_receive.Receiver()
    r.start(port=0 or 11913)
    yield r
    r.stop()


def test_what_the_machine_sends_is_written_whole_to_the_waiting_folder(receiver, qtbot):
    got: list[str] = []
    receiver.arrived.connect(got.append)
    ds = xray(patient_id="SSH-00012")
    assert send(receiver.port, ds) == [0]
    qtbot.waitUntil(lambda: len(got) == 1, timeout=3000)
    (path,) = dicom_receive.waiting()
    assert str(path) == got[0]
    info = dicom.read_info(path)
    assert info.patient_id == "SSH-00012" and info.uid == ds.SOPInstanceUID


def test_the_receiver_stops_and_the_port_is_free_again(qapp):
    r = dicom_receive.Receiver()
    r.start(port=11914)
    assert r.running
    r.stop()
    assert not r.running
    r.start(port=11914)
    r.stop()


def test_a_port_in_use_is_said_plainly(receiver):
    other = dicom_receive.Receiver()
    with pytest.raises(OSError, match="cannot be used"):
        other.start(port=receiver.port)
    assert not other.running


# ------------------------------------------------------------------ the app


@pytest.fixture
def window(qtbot):
    from catchscope.ui.main_window import MainWindow

    w = MainWindow()
    qtbot.addWidget(w)
    w.show()
    w.asked = []

    def ask(who, count, waiting):
        w.asked.append((who, count, waiting))
        return w.answer

    w.answer = "leave"
    w.ask_other_patient = ask
    yield w
    w.close()


def open_case(window, number="T-1", step="review"):
    case = window.state.new_patient()
    case.name, case.number = "Test Person", number
    case.set_procedure("cag")
    window.go(step)
    return case


def test_receiving_is_off_until_switched_on_and_is_remembered(window, qtbot):
    from catchscope.ui.main_window import MainWindow

    assert not window.receiver.running
    assert window.receive_settings()[:3] == (False, 11112, "CATCHSCOPE")
    assert window.set_receiving(True, 11915, "theatre 2") == ""
    assert window.receiver.running and window.receiver.title == "THEATRE2"
    window.close()
    assert not window.receiver.running
    again = MainWindow()
    qtbot.addWidget(again)
    assert again.receiver.running and again.receiver.port == 11915
    again.close()


def test_pictures_for_the_open_patient_go_straight_into_the_case(window, qtbot):
    case = open_case(window, "SSH-00012")
    window.set_receiving(True, 11916, "CATCHSCOPE")
    assert send(11916, xray(patient_id="ssh 00012"), xray(patient_id="SSH-00012")) == [0, 0]
    qtbot.waitUntil(lambda: len(case.shots) == 2, timeout=5000)
    assert dicom_receive.waiting() == [] and window.asked == []
    assert len(list((case.folder / "dicom").glob("*.dcm"))) == 2


def test_pictures_for_someone_else_wait_and_are_never_added_unasked(window, qtbot):
    case = open_case(window, "T-1")
    window.set_receiving(True, 11917, "CATCHSCOPE")
    send(11917, xray(patient_id="T-2"))
    qtbot.waitUntil(lambda: "waiting" in window.toast_label.text(), timeout=5000)
    assert case.shots == [] and len(dicom_receive.waiting()) == 1
    window.go("capture")  # moving about the case still adds nothing
    assert case.shots == []
    window.take_waiting()
    assert window.asked == [("Test Person, T-2", 1, True)]
    assert case.shots == [] and len(dicom_receive.waiting()) == 1
    window.answer = "add"
    window.take_waiting()
    assert len(case.shots) == 1 and dicom_receive.waiting() == []


def test_waiting_pictures_come_in_when_their_patient_is_opened(window, qtbot):
    window.set_receiving(True, 11918, "CATCHSCOPE")
    send(11918, xray(patient_id="T-7"))
    qtbot.waitUntil(lambda: len(dicom_receive.waiting()) == 1, timeout=5000)
    qtbot.wait(600)  # the arrival is noticed while no case is open
    case = open_case(window, "T-7")
    assert len(case.shots) == 1 and dicom_receive.waiting() == []


def test_waiting_pictures_can_be_deleted(window, qtbot):
    open_case(window, "T-1")
    dicom_receive.inbox().mkdir(parents=True)
    save(xray(patient_id="T-9"), dicom_receive.inbox() / "a.dcm")
    window.answer = "delete"
    window.take_waiting()
    assert dicom_receive.waiting() == []
    assert window.state.case.shots == []


def test_a_disc_for_another_patient_is_asked_about(window, tmp_path):
    case = open_case(window, "T-1")
    save(xray(patient_id="T-1"), tmp_path / "IM1")
    save(xray(patient_id="T-5"), tmp_path / "IM2")
    window.screens["review"].import_disc(tmp_path)
    assert len(case.shots) == 1
    assert window.asked == [("Test Person, T-5", 1, False)]
    assert (tmp_path / "IM2").exists()  # a disc is never changed
    window.screens["review"].import_files([tmp_path / "IM2"])
    assert len(window.asked) == 2 and len(case.shots) == 1


def test_only_the_named_machine_is_let_in(window):
    from pynetdicom import AE

    window.set_receiving(True, 11919, "CATCHSCOPE", only_from="CATHLAB1")
    ae = AE(ae_title="CARM")
    ae.add_requested_context(XA, ExplicitVRLittleEndian)
    assoc = ae.associate("127.0.0.1", 11919, ae_title="CATCHSCOPE")
    assert not assoc.is_established


def test_settings_shows_what_to_type_into_the_machine(window):
    window.go("settings")
    panel = window.screens["settings"]
    assert panel.receive_note.text().startswith("Off.")
    panel.receive_port.setText("11920")
    panel.receive.setChecked(True)
    assert window.receiver.running and window.receiver.port == 11920
    assert "port 11920, name CATCHSCOPE" in panel.receive_note.text()
    panel.receive.setChecked(False)
    assert not window.receiver.running
