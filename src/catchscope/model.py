"""What the app knows while it runs: today's list, the open case, its pictures."""

from __future__ import annotations

import os
import re
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

from PySide6.QtCore import QObject, QStandardPaths, Signal
from PySide6.QtGui import QImage

from catchscope.capture.demo_scope import demo_image
from catchscope.hospital_number import load_format
from catchscope.organs import PROCEDURES, Procedure, sentence_for, toggle_finding

WAITING, REPORT_DUE, DONE = "Waiting", "Report due", "Done"
MARK_KINDS = ("arrow", "circle")
PICTURE_TYPES = (".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff")
VIDEO_TYPES = (".mkv", ".mp4", ".mov", ".avi", ".m4v", ".webm", ".mpg", ".mpeg", ".wmv")


def data_dir() -> Path:
    """Where cases are kept. CATCHSCOPE_DATA overrides it (tests use this)."""
    override = os.environ.get("CATCHSCOPE_DATA")
    if override:
        return Path(override)
    base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
    return Path(base or Path.home() / ".catchscope")


def safe_name(text: str) -> str:
    """Text that is safe as a file or folder name on every system."""
    cleaned = re.sub(r"[^A-Za-z0-9 _.-]+", "", text).strip(" .")
    return cleaned[:60] or "unnamed"


@dataclass
class Mark:
    kind: str  # "arrow" or "circle"
    x: float  # 0..120 across the picture
    y: float  # 0..100 down the picture


@dataclass
class Shot:
    id: str
    site: int
    image: QImage
    name: str
    path: Path | None = None  # None for sample pictures, which are never saved
    star: bool = False
    note: str = ""
    marks: list[Mark] = field(default_factory=list)

    @property
    def caption(self) -> str:
        return self.note or self.name


@dataclass
class Clip:
    """One video recording."""

    id: str
    path: Path
    seconds: float = 0.0

    @property
    def length(self) -> str:
        whole = int(round(self.seconds))
        return f"{whole // 60}:{whole % 60:02d}"

    def title(self, number: int) -> str:
        """The length is left out until it is known (an imported video, not yet played)."""
        return f"Video {number}, {self.length}" if self.seconds > 0 else f"Video {number}"


@dataclass
class Case:
    name: str = ""
    age_sex: str = ""
    number: str = ""
    proc: str = "egd"
    consultant: str = ""
    referred_by: str = ""
    reason: str = ""
    when: str = ""
    sample: bool = False
    shots: list[Shot] = field(default_factory=list)
    clips: list[Clip] = field(default_factory=list)
    voice: list[Clip] = field(default_factory=list)  # spoken notes
    kept_in: Path | None = None  # set when the case was loaded from disk
    finds: dict[str, list[str]] = field(default_factory=dict)
    texts: dict[str, str] = field(default_factory=dict)
    details: dict[str, str] = field(default_factory=dict)  # see Procedure.details
    conclusion: str = ""
    signed: bool = False
    signed_at: datetime | None = None
    started: bool = False
    day: date = field(default_factory=date.today)
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:10])

    @property
    def procedure(self) -> Procedure:
        return PROCEDURES[self.proc]

    @property
    def begun(self) -> bool:
        """Something is already kept under this number, so the number was accepted."""
        return bool(
            self.sample or self.started or self.shots or self.clips or self.voice or self.signed
        )

    @property
    def needed(self) -> str:
        """What is still missing before the camera opens, in words. Empty when nothing is.

        The hospital's number format applies to new cases only: a case that already has
        something in it was accepted under the format of its day and always opens.
        """
        if not (self.name.strip() and self.number.strip()):
            return "A name and a hospital number are needed before the camera opens."
        if self.begun:
            return ""
        fmt = load_format()
        return "" if fmt.fits(fmt.tidy(self.number)) else f"The hospital number must be {fmt.rule}."

    @property
    def ready(self) -> bool:
        return not self.needed

    @property
    def initials(self) -> str:
        words = self.name.split()
        return "".join(w[0] for w in words)[:2].upper() if words else "?"

    @property
    def status(self) -> str:
        if self.signed:
            return DONE
        return REPORT_DUE if (self.started or self.shots or self.clips) else WAITING

    @property
    def folder(self) -> Path:
        # The name does not use the patient's details, so it never changes after the first save.
        return self.kept_in or data_dir() / "cases" / f"{self.day.isoformat()} {self.id}"

    def done_sites(self) -> set[int]:
        # Pictures that were imported or kept from a video belong to no view (site -1).
        return {s.site for s in self.shots if s.site >= 0}

    def next_site(self) -> int:
        done = self.done_sites()
        n = len(self.procedure.sites)
        return next((k for k in range(n) if k not in done), n - 1)

    def starred(self) -> list[Shot]:
        return [s for s in self.shots if s.star]

    def star_one_of_each(self) -> None:
        seen: set[int] = set()
        for s in self.shots:
            s.star = s.site not in seen
            seen.add(s.site)

    def set_procedure(self, key: str) -> None:
        if key == self.proc:
            return
        if key not in PROCEDURES:
            raise ValueError(f"no procedure called {key!r}")
        self.proc = key
        self.shots.clear()
        self.finds.clear()
        self.texts.clear()
        self.details.clear()
        self.signed = False

    def detail_lines(self) -> list[tuple[str, str]]:
        """The filled-in extra lines of this procedure, as (caption, text)."""
        return [
            (caption, self.details[key].strip())
            for key, caption, _ in self.procedure.details
            if self.details.get(key, "").strip()
        ]

    def tap_finding(self, group: str, option: str) -> None:
        chosen = toggle_finding(self.finds.get(group, []), option)
        self.finds[group] = chosen
        self.texts[group] = sentence_for(chosen)
        self.signed = False

    def all_normal(self) -> None:
        for group, options in self.procedure.groups:
            if "Normal" in options:  # "what was done" has no normal
                self.finds[group] = ["Normal"]
                self.texts[group] = sentence_for(["Normal"])
        self.signed = False

    def report_lines(self) -> list[tuple[str, str]]:
        return [
            (g, self.texts[g]) for g, _ in self.procedure.groups if self.texts.get(g, "").strip()
        ]


_SAMPLES = (
    ("4:00 PM", "Kiran Joshi", "58, male", "H-20411", "colo", "Dr Negi", DONE),
    ("4:45 PM", "Farah Khan", "34, female", "H-20398", "egd", "Dr Rao", REPORT_DUE),
    ("5:30 PM", "Asha Verma", "46, female", "H-20417", "egd", "Dr Rao", WAITING),
    ("6:00 PM", "Joseph Lobo", "63, male", "H-20420", "bron", "Dr Fernandes", WAITING),
    ("6:30 PM", "Meena Pillai", "51, female", "H-20388", "colo", "Dr Rao", WAITING),
    ("7:15 PM", "Tashi Dorje", "29, male", "H-20425", "lap", "Dr Negi", WAITING),
    ("7:45 PM", "Gurpreet Sandhu", "61, male", "H-20431", "cag", "Dr Fernandes", REPORT_DUE),
    ("8:15 PM", "Lakshmi Nair", "72, female", "H-20436", "carm", "Dr Negi", WAITING),
)
CONSULTANTS = ("Dr Rao", "Dr Negi", "Dr Fernandes")


def sample_cases() -> list[Case]:
    """Invented patients, so the app can be tried before it is linked to anything."""
    cases = []
    for k, (when, name, age, number, proc, doc, status) in enumerate(_SAMPLES):
        case = Case(
            name=name, age_sex=age, number=number, proc=proc, consultant=doc, when=when, sample=True
        )
        if status != WAITING:
            for j, site in enumerate(case.procedure.sites):
                case.shots.append(
                    Shot(
                        id=f"s{k}_{j}",
                        site=j,
                        image=demo_image(site.look, 480, 2 + j, k),
                        name=site.name,
                        star=j % 3 == 0,
                    )
                )
            case.started = True
            if status == DONE:
                case.all_normal()
                case.signed = True
                case.signed_at = datetime.now()
        cases.append(case)
    return cases


class AppState(QObject):
    """The one place screens read from and write to. ``changed`` means redraw."""

    changed = Signal()

    def __init__(
        self, parent: QObject | None = None, with_samples: bool = True, load: bool = True
    ) -> None:
        super().__init__(parent)
        self.cases: list[Case] = sample_cases() if with_samples else []
        self.unread: list[str] = []  # saved case folders that could not be read
        self.save_problem = ""
        self._saved: dict[str, str] = {}
        if load:
            from catchscope import store

            saved, self.unread = store.load_cases()
            for case in saved:
                self._saved[case.id] = store.case_text(case)
            self.cases += saved
        self.changed.connect(self.save)
        self.case: Case | None = None
        self.site: int | None = None  # view picked on the map; None follows the next empty one
        self.selected_shot: str | None = None

    def today(self) -> list[Case]:
        """Today's list: the samples and the cases made today. Older ones are in the library."""
        now = date.today()
        return [c for c in self.cases if c.sample or c.day == now]

    def save(self) -> bool:
        """Write the open case to disk if anything in it changed. True if it wrote."""
        from catchscope import store

        case = self.case
        if case is None or case.sample or not store.has_content(case):
            return False
        text = store.case_text(case)
        if self._saved.get(case.id) == text:
            return False
        try:
            store.save_case(case, text)
        except OSError as err:  # a full or unplugged disk must not stop the procedure
            self.save_problem = f"This case could not be saved: {err}"
            return False
        self.save_problem = ""
        self._saved[case.id] = text
        return True

    def add_voice(self, path: Path, seconds: float) -> Clip:
        assert self.case is not None
        note = Clip(id=uuid.uuid4().hex[:8], path=path, seconds=seconds)
        self.case.voice.append(note)
        self.case.started = True
        self.changed.emit()
        return note

    def add_clip(self, path: Path, seconds: float) -> Clip:
        assert self.case is not None
        clip = Clip(id=uuid.uuid4().hex[:8], path=path, seconds=seconds)
        self.case.clips.append(clip)
        self.case.started = True
        self.changed.emit()
        return clip

    def other_visits(self, case: Case) -> list[Case]:
        """Other saved visits of the same patient (same hospital number), newest first."""
        number = case.number.strip().casefold()
        if not number:
            return []
        found = [
            c
            for c in self.cases
            if c is not case and c.sample == case.sample and c.number.strip().casefold() == number
        ]
        return sorted(found, key=lambda c: c.day, reverse=True)

    def waiting(self) -> list[Case]:
        return [c for c in self.today() if c.status == WAITING]

    def open_case(self, case: Case) -> None:
        self.save()  # the case being left is written first
        self.case = case
        self.site = None
        self.selected_shot = None
        self.changed.emit()

    def new_patient(self) -> Case:
        case = Case(
            when=datetime.now().strftime("%-I:%M %p")
            if os.name != "nt"
            else datetime.now().strftime("%I:%M %p").lstrip("0")
        )
        self.cases.append(case)
        self.open_case(case)
        return case

    def current_site(self) -> int:
        assert self.case is not None
        return self.site if self.site is not None else self.case.next_site()

    def add_shot(self, image: QImage, site: int | None = None, name: str = "") -> Shot:
        """Keep a photo: saved at once as a lossless PNG in the case folder.

        Without ``site`` it goes to the view the map is on. ``site=-1`` keeps a
        picture that belongs to no view, such as a frame from a video.
        """
        case = self.case
        if case is None:
            raise RuntimeError("no case is open")
        if image.isNull():
            raise ValueError("there is no picture to save")
        from_camera = site is None
        k = self.current_site() if from_camera else site
        shot = Shot(
            id=uuid.uuid4().hex[:8],
            site=k,
            image=image.copy(),
            name=name or (case.procedure.sites[k].name if k >= 0 else "Picture"),
        )
        case.folder.mkdir(parents=True, exist_ok=True)
        path = case.folder / f"{len(case.shots) + 1:03d} {safe_name(shot.name)} {shot.id}.png"
        if not image.save(str(path), "PNG"):
            raise OSError(f"The picture could not be saved to {path}")
        shot.path = path
        case.shots.append(shot)
        case.started = True
        case.signed = False
        self.site = None
        self.changed.emit()
        return shot

    def import_files(self, paths: list[Path]) -> tuple[int, int, list[str]]:
        """Copy pictures and videos into the open case, for example from a flash drive.

        Returns how many pictures and videos came in, and the names of files
        that were left out. The files on the drive are not changed.
        """
        import shutil

        from catchscope import dicom

        case = self.case
        if case is None:
            raise RuntimeError("no case is open")
        pictures = videos = 0
        left_out: list[str] = []
        for path in paths:
            kind = path.suffix.lower()
            try:
                if kind not in PICTURE_TYPES + VIDEO_TYPES and dicom.is_dicom(path):
                    added = self.import_dicom(path)
                    pictures += added[0]
                    videos += added[1]
                elif kind in PICTURE_TYPES:
                    image = QImage(str(path))
                    if image.isNull():
                        raise ValueError("not a readable picture")
                    self.add_shot(image, site=-1, name=path.stem[:60])
                    pictures += 1
                elif kind in VIDEO_TYPES:
                    case.folder.mkdir(parents=True, exist_ok=True)
                    number = len(case.clips) + 1
                    out = case.folder / f"video {number:02d} {uuid.uuid4().hex[:6]}{kind}"
                    shutil.copyfile(path, out)
                    self.add_clip(out, 0.0)
                    videos += 1
                else:
                    left_out.append(path.name)
            except (OSError, ValueError):
                left_out.append(path.name)
        return pictures, videos, left_out

    def import_dicom(self, path: Path) -> tuple[int, int]:
        """Bring one DICOM file into the open case. Returns (pictures, videos) added.

        A single picture becomes a photo and a run becomes a video. A dose
        report fills the dose and screening time on the report where they are
        still empty. The DICOM file itself is kept, untouched, in the case's
        ``dicom`` folder. Raises ValueError when the file cannot be read.
        """
        import shutil

        from catchscope import dicom

        case = self.case
        if case is None:
            raise RuntimeError("no case is open")
        info = dicom.read_info(path)
        pictures = videos = 0
        if info.frames == 0:
            if not info.dose_report:
                raise ValueError(f"{path.name} holds no picture")
            found = dicom.read_dose(path)
            wanted = {key for key, _, _ in case.procedure.details}
            for key, text in found.items():
                if key in wanted and not case.details.get(key, "").strip():
                    case.details[key] = f"{text} (from the machine)"
                    case.signed = False
        else:
            images = dicom.read_pictures(path)
            name = (info.title or "X-ray picture")[:60]
            if len(images) == 1:
                self.add_shot(images[0], site=-1, name=name)
                pictures = 1
            else:
                from catchscope.capture.recorder import EXTENSION, write_video

                case.folder.mkdir(parents=True, exist_ok=True)
                number = len(case.clips) + 1
                out = case.folder / f"video {number:02d} {uuid.uuid4().hex[:6]}{EXTENSION}"
                try:
                    seconds = write_video(images, out, info.fps)
                except (OSError, ImportError, RuntimeError):
                    # No video could be made: keep the middle of the run as a photo instead.
                    out.unlink(missing_ok=True)
                    self.add_shot(images[len(images) // 2], site=-1, name=name)
                    pictures = 1
                else:
                    self.add_clip(out, seconds)
                    videos = 1
        kept = case.folder / "dicom"
        kept.mkdir(parents=True, exist_ok=True)
        target = kept / f"{safe_name(info.uid or uuid.uuid4().hex)}.dcm"
        if not target.exists():
            shutil.copyfile(path, target)
        case.started = True
        self.changed.emit()
        return pictures, videos

    def remove_shot(self, shot_id: str) -> None:
        """Take a picture out of the case. The saved file is kept on disk."""
        assert self.case is not None
        self.case.shots = [s for s in self.case.shots if s.id != shot_id]
        if self.selected_shot == shot_id:
            self.selected_shot = None
        self.case.signed = False
        self.changed.emit()

    def shot(self, shot_id: str | None) -> Shot | None:
        if self.case is None:
            return None
        return next((s for s in self.case.shots if s.id == shot_id), None)

    def sign(self) -> None:
        assert self.case is not None
        self.case.signed = True
        self.case.signed_at = datetime.now()
        self.changed.emit()

    def amend(self) -> None:
        assert self.case is not None
        self.case.signed = False
        self.changed.emit()
