"""Read DICOM pictures from X-ray machines: single pictures, runs and dose reports.

DICOM is the format angiography machines and C-arms use when they send their
pictures over the network or write them to a disc. CatchScope keeps every
DICOM file it takes in, untouched, beside the picture or video made from it,
so nothing the machine sent is lost by the conversion.

The pictures made here are for the record and the report. They are 8-bit
copies shown with the window the machine stored; the kept DICOM file is the
original.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtGui import QImage

# Structured reports that carry the radiation dose of a procedure.
DOSE_REPORTS = {
    "1.2.840.10008.5.1.4.1.1.88.67",  # X-Ray Radiation Dose SR
    "1.2.840.10008.5.1.4.1.1.88.22",  # Enhanced SR, used by some older machines
    "1.2.840.10008.5.1.4.1.1.88.33",  # Comprehensive SR
}
# The totals looked for in a dose report, by their DICOM code.
_DOSE_CODES = {
    "113722": "Dose area product",
    "113725": "Reference point dose",
}
_TIME_CODES = {"113730": "Fluoroscopy time"}
DEFAULT_FPS = 15.0


def is_dicom(path: Path) -> bool:
    """True for a DICOM file, whatever it is called. Discs often use names with no ending."""
    try:
        with path.open("rb") as f:
            return f.read(132)[128:] == b"DICM"
    except OSError:
        return False


@dataclass(frozen=True)
class Info:
    """What a DICOM file says about itself, read without opening its picture."""

    path: Path
    patient_name: str = ""
    patient_id: str = ""
    modality: str = ""
    title: str = ""
    frames: int = 0  # 0: no picture inside, for example a dose report
    fps: float = DEFAULT_FPS
    uid: str = ""
    dose_report: bool = False

    @property
    def who(self) -> str:
        return ", ".join(x for x in (self.patient_name, self.patient_id) if x) or "no name"


def _name(value) -> str:
    if value is None:
        return ""
    given, family = getattr(value, "given_name", ""), getattr(value, "family_name", "")
    return " ".join(x for x in (given, family) if x) or str(value).replace("^", " ").strip()


def _number(value, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def read_info(path: Path) -> Info:
    """Read the heading of a DICOM file. Raises ValueError if it is not one."""
    from pydicom import dcmread
    from pydicom.errors import InvalidDicomError

    try:
        ds = dcmread(path, stop_before_pixels=True)
    except (InvalidDicomError, OSError, EOFError) as err:
        raise ValueError(f"{path.name} is not a readable DICOM file") from err
    has_picture = "Rows" in ds and "Columns" in ds
    fps = _number(ds.get("CineRate")) or _number(ds.get("RecommendedDisplayFrameRate"))
    if not fps and _number(ds.get("FrameTime")) > 0:
        fps = 1000.0 / _number(ds.get("FrameTime"))
    sop_class = str(ds.get("SOPClassUID", ""))
    return Info(
        path=path,
        patient_name=_name(ds.get("PatientName")),
        patient_id=str(ds.get("PatientID", "") or "").strip(),
        modality=str(ds.get("Modality", "") or ""),
        title=str(ds.get("SeriesDescription", "") or ds.get("StudyDescription", "") or "").strip(),
        frames=max(1, int(_number(ds.get("NumberOfFrames"), 1))) if has_picture else 0,
        fps=min(60.0, fps) if fps >= 1 else DEFAULT_FPS,
        uid=str(ds.get("SOPInstanceUID", "") or ""),
        dose_report=sop_class in DOSE_REPORTS or str(ds.get("Modality", "")) == "SR",
    )


def same_patient(hospital_number: str, patient_id: str) -> bool:
    """Do a case's number and a DICOM patient ID name the same person?

    Spaces, dashes and capitals are ignored. Two empty numbers never match.
    """

    def tidy(text: str) -> str:
        return re.sub(r"[^a-z0-9]", "", text.casefold())

    return bool(tidy(hospital_number)) and tidy(hospital_number) == tidy(patient_id)


def read_pictures(path: Path) -> list[QImage]:
    """Every frame of a DICOM file as a picture: one for a still, many for a run.

    Raises ValueError when the file has no picture or it cannot be decoded.
    """
    import numpy as np
    from pydicom import dcmread
    from pydicom.pixels import pixel_array

    try:
        ds = dcmread(path, stop_before_pixels=True)
        if "Rows" not in ds:
            raise ValueError(f"{path.name} holds no picture")
        frames = pixel_array(path)  # colour comes back as RGB
    except ValueError:
        raise
    except Exception as err:  # a missing decoder, a damaged file
        raise ValueError(f"The picture in {path.name} could not be decoded: {err}") from err
    count = max(1, int(_number(ds.get("NumberOfFrames"), 1)))
    colour = int(_number(ds.get("SamplesPerPixel"), 1)) == 3
    if count == 1:
        frames = frames[np.newaxis, ...]
    out: list[QImage] = []
    if colour:
        for frame in frames:
            data = np.ascontiguousarray(frame, dtype=np.uint8)
            h, w = data.shape[:2]
            out.append(QImage(data.tobytes(), w, h, 3 * w, QImage.Format.Format_RGB888).copy())
        return out
    slope, offset = _number(ds.get("RescaleSlope"), 1.0) or 1.0, _number(ds.get("RescaleIntercept"))
    centre, width = _first(ds.get("WindowCenter")), _first(ds.get("WindowWidth"))
    if centre is not None and width is not None and width >= 1:
        low, high = centre - width / 2, centre + width / 2
    else:  # no window stored: use the darkest and brightest of the whole run, so it never flickers
        low, high = float(frames.min()) * slope + offset, float(frames.max()) * slope + offset
    span = max(high - low, 1e-6)
    inverted = str(ds.get("PhotometricInterpretation", "")) == "MONOCHROME1"
    if str(ds.get("PresentationLUTShape", "")) == "INVERSE":
        inverted = not inverted
    for frame in frames:
        grey = np.clip((frame.astype(np.float32) * slope + offset - low) / span, 0.0, 1.0)
        data = np.ascontiguousarray(np.rint(grey * 255).astype(np.uint8))
        if inverted:
            data = 255 - data
        h, w = data.shape
        out.append(QImage(data.tobytes(), w, h, w, QImage.Format.Format_Grayscale8).copy())
    return out


def _first(value) -> float | None:
    """Window values may be one number or several; the first is the machine's main one."""
    if value is None:
        return None
    try:
        return (
            float(value[0])
            if hasattr(value, "__len__") and not isinstance(value, str)
            else (float(value))
        )
    except (TypeError, ValueError, IndexError):
        return None


def read_dose(path: Path) -> dict[str, str]:
    """The totals of a radiation dose report, as text with the machine's own units.

    Returns ``{"dose": ..., "time": ...}`` with only the parts that were found.
    The numbers are copied, never converted, so no unit can be got wrong here.
    """
    from pydicom import dcmread

    try:
        ds = dcmread(path)
    except Exception as err:
        raise ValueError(f"{path.name} is not a readable DICOM file") from err
    doses: list[str] = []
    times: list[str] = []

    def walk(items) -> None:
        for item in items or []:
            try:
                code = str(item.ConceptNameCodeSequence[0].CodeValue)
                measured = item.MeasuredValueSequence[0]
                value = str(measured.NumericValue)
                unit = str(measured.MeasurementUnitsCodeSequence[0].CodeValue)
            except (AttributeError, IndexError, KeyError):
                code = ""
            if code in _DOSE_CODES:
                doses.append(f"{_DOSE_CODES[code]} {value} {unit}")
            elif code in _TIME_CODES:
                times.append(f"{value} {unit}")
            walk(item.get("ContentSequence"))

    walk(ds.get("ContentSequence"))
    found = {}
    if doses:
        found["dose"] = "; ".join(doses)
    if times:
        found["time"] = "; ".join(times)
    return found


def find_files(folder: Path, limit: int = 5000) -> list[Path]:
    """Every DICOM file under a folder or disc, in name order."""
    found: list[Path] = []
    for path in sorted(folder.rglob("*")):
        if path.is_file() and path.name.upper() != "DICOMDIR" and is_dicom(path):
            found.append(path)
            if len(found) >= limit:
                break
    return found


def self_check() -> str:
    """Read a small made-up X-ray, plain and compressed. Returns what failed, or ""."""
    import tempfile

    try:
        import numpy as np
        import pynetdicom  # noqa: F401
        from pydicom.dataset import Dataset, FileMetaDataset
        from pydicom.pixels import get_decoder
        from pydicom.uid import (
            ExplicitVRLittleEndian,
            JPEG2000Lossless,
            JPEGBaseline8Bit,
            JPEGLosslessSV1,
            JPEGLSLossless,
            RLELossless,
            generate_uid,
        )
    except ImportError as err:
        return f"A DICOM library is missing: {err}"
    ds = Dataset()
    ds.file_meta = FileMetaDataset()
    ds.file_meta.MediaStorageSOPClassUID = "1.2.840.10008.5.1.4.1.1.12.1"
    ds.file_meta.MediaStorageSOPInstanceUID = generate_uid()
    ds.file_meta.TransferSyntaxUID = ExplicitVRLittleEndian
    ds.SOPClassUID = ds.file_meta.MediaStorageSOPClassUID
    ds.SOPInstanceUID = ds.file_meta.MediaStorageSOPInstanceUID
    ds.Rows, ds.Columns, ds.SamplesPerPixel = 64, 64, 1
    ds.PhotometricInterpretation = "MONOCHROME2"
    ds.BitsAllocated = ds.BitsStored = 8
    ds.HighBit, ds.PixelRepresentation = 7, 0
    plain = np.repeat(np.arange(0, 256, 4, dtype=np.uint8), 64).reshape(64, 64).T.copy()
    plain[:, 63] = 255
    failed = []
    with tempfile.TemporaryDirectory() as folder:
        for name, syntax in (
            ("plain", None),
            ("RLE", RLELossless),
            ("JPEG 2000", JPEG2000Lossless),
        ):
            try:
                ds.file_meta.TransferSyntaxUID = ExplicitVRLittleEndian
                ds.PixelData = plain.tobytes()
                if syntax is not None:
                    ds.compress(syntax, plain)
                path = Path(folder) / f"{name}.dcm"
                ds.save_as(path, enforce_file_format=True)
                (image,) = read_pictures(path)
                if image.pixelColor(63, 63).red() != 255 or image.pixelColor(0, 0).red() != 0:
                    failed.append(f"{name} (wrong picture)")
            except Exception as err:
                failed.append(f"{name} ({err})")
    # These cannot be written here, so only the presence of their reader is checked.
    for name, syntax in (
        ("JPEG", JPEGBaseline8Bit),
        ("lossless JPEG", JPEGLosslessSV1),
        ("JPEG-LS", JPEGLSLossless),
    ):
        if not get_decoder(syntax).is_available:
            failed.append(f"{name} (no reader installed)")
    return f"These kinds of DICOM picture cannot be read: {'; '.join(failed)}" if failed else ""
