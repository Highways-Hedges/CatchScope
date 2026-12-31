"""Procedures: the organ drawing, the views to photograph, and report choices.

DRAFT CLINICAL CONTENT. The gastroscopy map follows the usual photo stations.
The colonoscopy, bronchoscopy and laparoscopy maps, and every ready-made
report sentence, are first drafts that a consultant must check and correct
before clinical use.

The X-ray rooms (angiograms in the cath lab, the C-arm in orthopaedic theatre)
are first drafts too: their views, report choices and sentences need a
cardiologist's, radiologist's or orthopaedic surgeon's check.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Look:
    """How the demo picture looks at a view. Only the demo camera uses this."""

    c: tuple[int, int, int] = (214, 120, 104)
    holes: tuple[tuple[float, float, float], ...] = ((0.0, 0.0, 1.0),)
    folds: int = 5
    amp: float = 0.35
    k: float = 1.0
    scope: bool = False
    kind: str = "lumen"  # "lumen" (endoscope), "vessel" or "bone" (X-ray, drawn in grey)


@dataclass(frozen=True)
class Site:
    name: str
    x: float  # on the 260 x 380 drawing
    y: float
    look: Look = field(default_factory=Look)


@dataclass(frozen=True)
class Procedure:
    key: str
    name: str
    fills: tuple[str, ...]
    tubes: tuple[tuple[str, int], ...]
    sites: tuple[Site, ...]
    groups: tuple[tuple[str, tuple[str, ...]], ...]
    reviewed: bool = False
    room: str = "Endoscopy"
    xray: bool = False  # X-ray pictures are shown whole, never cut to the endoscope shape
    # Extra lines for the report, typed by the doctor: (key, caption, example).
    details: tuple[tuple[str, str, str], ...] = ()

    @property
    def views_label(self) -> str:
        return f"{len(self.sites)} views"


ROOMS = ("Endoscopy", "Cath lab", "Orthopaedic theatre")

_TIME = ("time", "Screening time", "Minutes, as shown on the machine")
_DOSE = ("dose", "Radiation dose", "As shown on the machine, with its unit")
_ANGIO_DETAILS = (
    ("access", "Access site", "For example right wrist (radial)"),
    ("contrast", "Contrast used", "Name and millilitres"),
    _TIME,
    _DOSE,
    ("devices", "Stents and devices", "Type and size, if any were used"),
)
_VESSEL = ("Normal", "Narrowed", "Blocked", "Stent in place")
_TREATMENT = ("Balloon done", "Stent placed", "No treatment needed")


def _v(name, x, y, folds=3, k=1.0) -> Site:
    """A view of blood vessels filled with contrast."""
    return Site(name, x, y, Look(c=(150, 150, 150), folds=folds, k=k, kind="vessel"))


def _b(name, x, y, folds=0, k=1.0) -> Site:
    """A view of bone. ``folds`` is the number of screws shown, ``k`` the tilt."""
    return Site(name, x, y, Look(c=(96, 96, 96), folds=folds, k=k, kind="bone"))


def _s(name, x, y, **kw) -> Site:
    if "holes" in kw:
        kw["holes"] = tuple(tuple(h) for h in kw["holes"])
    return Site(name, x, y, Look(**kw))


PROCEDURES: dict[str, Procedure] = {
    "egd": Procedure(
        "egd",
        "Gastroscopy",
        (
            "M126 112C130 84 150 62 182 64C222 66 238 106 234 158C230 214 196 268 140 280C112 286 88 280 78 264C72 252 80 240 96 240C124 240 146 222 148 190C150 160 128 140 126 112Z",
        ),
        (
            ("M120 16C120 60 122 90 131 116", 26),
            ("M88 258C64 244 46 246 40 270C36 300 36 330 50 348C62 362 88 360 106 350", 24),
        ),
        (
            _s("Upper oesophagus", 120, 26, c=(226, 160, 146), amp=0.15),
            _s("Lower oesophagus", 122, 68, c=(222, 150, 138), amp=0.2),
            _s("Z-line", 131, 112, c=(230, 168, 154), amp=0.2, k=0.8),
            _s("Fundus and cardia", 190, 92, c=(208, 98, 80), amp=0.5, folds=3, scope=True, k=1.6),
            _s("Body, forward view", 208, 150, c=(212, 96, 80), amp=0.7, folds=7),
            _s(
                "Body, looking back", 178, 176, c=(204, 92, 78), amp=0.5, folds=4, scope=True, k=1.4
            ),
            _s(
                "Angulus",
                154,
                222,
                c=(216, 112, 94),
                amp=0.3,
                folds=3,
                holes=[(-0.35, 0.25, 1), (0.5, -0.3, 0.6)],
            ),
            _s("Antrum", 112, 262, c=(226, 128, 108), amp=0.16, folds=3, k=0.42),
            _s("Duodenal bulb", 60, 250, c=(226, 150, 112), amp=0.2, k=0.7),
            _s("Second part of duodenum", 38, 316, c=(230, 164, 112), amp=0.6, folds=9),
        ),
        (
            ("Oesophagus", ("Normal", "Oesophagitis", "Hiatus hernia", "Varices")),
            ("Stomach", ("Normal", "Redness", "Erosions", "Ulcer", "Polyp")),
            ("Duodenum", ("Normal", "Redness", "Ulcer", "Biopsy taken")),
        ),
        reviewed=False,
    ),
    "colo": Procedure(
        "colo",
        "Colonoscopy",
        (),
        (
            (
                "M132 352V318C132 296 156 306 172 296C196 282 214 270 214 240V112C214 92 206 74 190 82C160 104 110 108 80 84C62 70 46 84 46 108V236C46 262 60 272 74 264",
                28,
            ),
        ),
        (
            _s("Rectum", 132, 336, c=(220, 126, 106), amp=0.3, folds=3),
            _s(
                "Sigmoid colon",
                176,
                294,
                c=(222, 130, 104),
                amp=0.5,
                folds=6,
                holes=[(0.3, 0.1, 1)],
            ),
            _s("Descending colon", 214, 210, c=(226, 136, 110), amp=0.5, folds=7),
            _s("Splenic flexure", 206, 88, c=(210, 110, 100), amp=0.4, holes=[(-0.4, -0.2, 1)]),
            _s("Transverse colon", 132, 102, c=(226, 134, 108), amp=0.8, folds=7),
            _s("Hepatic flexure", 58, 84, c=(204, 110, 112), amp=0.4, holes=[(0.4, 0.2, 1)]),
            _s("Ascending colon", 46, 170, c=(224, 134, 104), amp=0.8, folds=6),
            _s("Caecum", 58, 252, c=(226, 138, 106), amp=0.3, k=0.35),
        ),
        (
            ("Rectum and sigmoid", ("Normal", "Haemorrhoids", "Polyp", "Diverticula")),
            ("Colon", ("Normal", "Polyp", "Diverticula", "Redness", "Biopsy taken")),
            ("Caecum", ("Normal", "Polyp", "Redness")),
        ),
    ),
    "bron": Procedure(
        "bron",
        "Bronchoscopy",
        (),
        (
            ("M130 20V148", 30),
            ("M130 148L74 208", 24),
            ("M130 148L190 214", 22),
            ("M74 208L36 206M74 208L66 290M66 262L34 296M66 290L74 336", 16),
            ("M190 214L226 202M190 214L200 330M196 280L230 306", 16),
        ),
        (
            _s("Trachea", 130, 64, c=(234, 184, 168), amp=0.5, folds=10),
            _s(
                "Carina",
                130,
                146,
                c=(232, 176, 160),
                amp=0.3,
                folds=6,
                holes=[(-0.45, 0, 0.8), (0.45, 0, 0.8)],
            ),
            _s(
                "Right upper lobe",
                38,
                206,
                c=(226, 160, 148),
                amp=0.3,
                holes=[(-0.3, 0.3, 0.6), (0.35, 0.2, 0.6), (0, -0.4, 0.6)],
            ),
            _s(
                "Right middle lobe",
                38,
                292,
                c=(226, 158, 146),
                amp=0.3,
                holes=[(-0.35, 0, 0.6), (0.35, 0, 0.6)],
            ),
            _s(
                "Right lower lobe",
                74,
                332,
                c=(220, 150, 140),
                amp=0.3,
                holes=[(-0.3, -0.3, 0.5), (0.4, -0.1, 0.5), (0, 0.4, 0.5)],
            ),
            _s(
                "Left upper lobe",
                224,
                204,
                c=(226, 160, 148),
                amp=0.3,
                holes=[(-0.3, 0.2, 0.6), (0.4, -0.2, 0.6)],
            ),
            _s(
                "Left lower lobe",
                201,
                326,
                c=(222, 152, 142),
                amp=0.3,
                holes=[(0, -0.4, 0.5), (-0.4, 0.3, 0.5), (0.4, 0.3, 0.5)],
            ),
        ),
        (
            ("Trachea and carina", ("Normal", "Redness", "Secretions", "Narrowing")),
            ("Right side", ("Normal", "Secretions", "Narrowing", "Washings taken")),
            ("Left side", ("Normal", "Secretions", "Narrowing", "Washings taken")),
        ),
    ),
    "lap": Procedure(
        "lap",
        "Laparoscopy",
        (
            "M104 12V38Q100 54 62 60Q34 68 36 108L52 178Q58 230 44 290L40 362H220L216 290Q202 230 208 178L224 108Q226 68 198 60Q160 54 156 38V12Z",
        ),
        (),
        (
            _s("Liver", 92, 104, c=(150, 62, 50), amp=0.1, holes=[(0.9, 0.7, 0.7)]),
            _s("Gallbladder", 88, 158, c=(150, 150, 106), amp=0.15, holes=[(0.8, -0.6, 0.7)]),
            _s("Stomach", 164, 112, c=(226, 150, 130), amp=0.2, holes=[(-0.8, 0.7, 0.7)]),
            _s("Bowel", 130, 218, c=(232, 172, 132), amp=0.8, folds=4, k=0.4),
            _s("Appendix", 88, 274, c=(230, 160, 124), amp=0.4, holes=[(0.6, 0.5, 0.7)]),
            _s("Pelvis", 132, 318, c=(220, 140, 120), amp=0.3, holes=[(0, 0.5, 1)]),
        ),
        (
            ("Upper abdomen", ("Normal", "Adhesions", "Gallstones")),
            ("Bowel and appendix", ("Normal", "Adhesions", "Inflamed")),
            ("Pelvis", ("Normal", "Adhesions", "Free fluid")),
        ),
    ),
    "cag": Procedure(
        "cag",
        "Coronary angiogram",
        (),
        (
            (
                "M130 118C104 84 46 96 46 158C46 226 100 284 130 332C160 284 214 226 214 158C214 96 156 84 130 118Z",
                3,
            ),  # the outline, for bearings
            ("M130 34V112", 26),
            ("M140 116C162 122 170 150 162 192C156 232 142 272 133 316", 9),
            ("M154 126C190 134 204 170 198 216", 9),
            ("M164 178L190 214", 6),
            ("M120 116C84 126 64 170 74 222C82 258 104 284 124 304", 9),
        ),
        (
            _v("Left main", 146, 116, folds=2, k=0.6),
            _v("Left anterior descending", 163, 176, folds=4, k=1.0),
            _v("Diagonal branches", 190, 214, folds=5, k=1.3),
            _v("Circumflex", 198, 160, folds=3, k=-1.0),
            _v("Right coronary", 70, 180, folds=2, k=-1.4),
            _v("Lower right coronary", 108, 288, folds=3, k=-0.7),
        ),
        (
            ("Left main", _VESSEL),
            ("Left anterior descending", _VESSEL),
            ("Circumflex", _VESSEL),
            ("Right coronary", _VESSEL),
            ("Treatment", _TREATMENT),
        ),
        room="Cath lab",
        xray=True,
        details=_ANGIO_DETAILS,
    ),
    "pag": Procedure(
        "pag",
        "Leg angiogram",
        (),
        (
            ("M130 18V84", 18),
            ("M130 84L96 142", 13),
            ("M130 84L164 142", 13),
            ("M96 142L90 256", 11),
            ("M164 142L170 256", 11),
            ("M90 256L86 300L76 362", 7),
            ("M86 300L98 362", 6),
            ("M170 256L174 300L184 362", 7),
            ("M174 300L162 362", 6),
        ),
        (
            _v("Aorta and pelvis arteries", 130, 62, folds=2, k=0.3),
            _v("Groin (common femoral)", 96, 142, folds=2, k=0.8),
            _v("Thigh (superficial femoral)", 93, 200, folds=1, k=0.4),
            _v("Knee (popliteal)", 90, 256, folds=2, k=0.6),
            _v("Calf arteries", 84, 314, folds=3, k=0.9),
            _v("Foot", 78, 358, folds=5, k=1.4),
        ),
        (
            ("Aorta and pelvis arteries", _VESSEL),
            ("Thigh", _VESSEL),
            ("Knee", _VESSEL),
            ("Below the knee", _VESSEL),
            ("Treatment", _TREATMENT),
        ),
        room="Cath lab",
        xray=True,
        details=(("side", "Side", "Right, left or both"),) + _ANGIO_DETAILS,
    ),
    "cer": Procedure(
        "cer",
        "Brain angiogram",
        (),
        (
            (
                "M130 22C62 22 40 84 46 136C52 188 90 214 130 214C170 214 208 188 214 136C220 84 198 22 130 22Z",
                3,
            ),  # the outline, for bearings
            ("M66 356C66 314 194 314 194 356", 18),
            ("M104 326C100 270 96 226 100 176", 10),
            ("M156 326C160 270 164 226 160 176", 10),
            ("M122 322V204L130 184", 6),
            ("M138 322V204L130 184V140", 6),
            ("M100 176C82 146 70 116 80 74", 6),
            ("M100 176C110 138 116 108 112 64", 6),
            ("M160 176C178 146 190 116 180 74", 6),
            ("M160 176C150 138 144 108 148 64", 6),
        ),
        (
            _v("Aortic arch", 130, 326, folds=3, k=0.2),
            _v("Right carotid in the neck", 100, 256, folds=1, k=0.4),
            _v("Right carotid in the head", 88, 112, folds=5, k=1.2),
            _v("Left carotid in the neck", 160, 256, folds=1, k=-0.4),
            _v("Left carotid in the head", 172, 112, folds=5, k=-1.2),
            _v("Vertebral and basilar", 130, 168, folds=4, k=0.1),
        ),
        (
            ("Right carotid", _VESSEL + ("Aneurysm",)),
            ("Left carotid", _VESSEL + ("Aneurysm",)),
            ("Vertebral and basilar", _VESSEL + ("Aneurysm",)),
            ("Treatment", ("Coiling done", "Stent placed", "No treatment needed")),
        ),
        room="Cath lab",
        xray=True,
        details=_ANGIO_DETAILS,
    ),
    "ang": Procedure(
        "ang",
        "Other angiogram",
        (),
        (
            ("M130 24V204", 22),
            ("M130 204L82 348", 15),
            ("M130 204L178 348", 15),
            ("M130 104L58 150", 8),
            ("M130 138L204 184", 8),
        ),
        (
            _v("First run", 130, 56, folds=1, k=0.2),
            _v("Main vessel", 130, 170, folds=2, k=0.5),
            _v("First branch", 70, 142, folds=3, k=-1.0),
            _v("Second branch", 192, 176, folds=3, k=1.0),
            _v("Late pictures", 98, 300, folds=5, k=0.8),
            _v("After treatment", 162, 300, folds=2, k=-0.6),
        ),
        (
            ("Vessel studied", ("Normal", "Narrowed", "Blocked", "Aneurysm", "Bleeding point")),
            ("Treatment", ("Balloon done", "Stent placed", "Vessel closed", "No treatment needed")),
        ),
        room="Cath lab",
        xray=True,
        details=(("vessel", "Vessel or region studied", "For example kidney arteries"),)
        + _ANGIO_DETAILS,
    ),
    "carm": Procedure(
        "carm",
        "C-arm surgery",
        (
            "M96 56a34 34 0 1 0 68 0a34 34 0 1 0 -68 0Z",
            "M88 324C88 300 172 300 172 324C172 354 152 364 130 354C108 364 88 354 88 324Z",
        ),
        (
            ("M130 78V306", 34),
            ("M153 128V256", 7),
        ),
        (
            _b("Before, front view (AP)", 62, 96),
            _b("Before, side view (lateral)", 198, 96, k=-1.0),
            _b("Reduction or guide wire", 130, 190, folds=1),
            _b("Implant going in", 198, 222, folds=2),
            _b("Final, front view (AP)", 62, 296, folds=4),
            _b("Final, side view (lateral)", 198, 296, folds=4, k=-1.0),
        ),
        (
            ("Before", ("Fracture", "Dislocation", "Deformity")),
            (
                "What was done",
                (
                    "Closed reduction",
                    "Open reduction",
                    "Plate and screws",
                    "Nail",
                    "Wires",
                    "Screws",
                    "External fixator",
                ),
            ),
            ("Final pictures", ("Position satisfactory", "Implants in place")),
        ),
        room="Orthopaedic theatre",
        xray=True,
        details=(
            ("part", "Body part and side", "For example left wrist"),
            ("implants", "Implants used", "Type and size"),
            _TIME,
            _DOSE,
        ),
    ),
}

# Draft sentences. A consultant must check these before clinical use.
SENTENCES: dict[str, str] = {
    "Normal": "Normal appearance.",
    "Oesophagitis": "Oesophagitis seen at the lower end.",
    "Hiatus hernia": "Hiatus hernia present.",
    "Varices": "Varices seen.",
    "Redness": "Patchy redness of the lining.",
    "Erosions": "Scattered erosions seen.",
    "Ulcer": "Ulcer seen. Size and site: ",
    "Polyp": "Polyp seen. Size and site: ",
    "Biopsy taken": "Biopsy taken.",
    "Haemorrhoids": "Haemorrhoids present.",
    "Diverticula": "Diverticula present.",
    "Secretions": "Secretions present and cleared.",
    "Narrowing": "Narrowing seen.",
    "Washings taken": "Washings taken.",
    "Adhesions": "Adhesions present.",
    "Gallstones": "Gallstones present.",
    "Inflamed": "Inflamed appearance.",
    "Free fluid": "Free fluid seen.",
    # X-ray rooms. The doctor types the site and the degree; the app measures nothing.
    "Narrowed": "Narrowed. Site and degree: ",
    "Blocked": "Blocked. Site: ",
    "Stent in place": "A stent from an earlier procedure is in place.",
    "Aneurysm": "Aneurysm seen. Site and size: ",
    "Bleeding point": "Bleeding point seen. Site: ",
    "Balloon done": "Balloon treatment done. Site: ",
    "Stent placed": "Stent placed. Site and size: ",
    "Coiling done": "Coiling done.",
    "Vessel closed": "The vessel was closed (embolisation). Site: ",
    "No treatment needed": "No treatment was needed.",
    "Fracture": "Fracture seen. Site and type: ",
    "Dislocation": "Dislocation seen. Site: ",
    "Deformity": "Deformity seen. Site: ",
    "Closed reduction": "Closed reduction done.",
    "Open reduction": "Open reduction done.",
    "Plate and screws": "Fixed with a plate and screws.",
    "Nail": "Fixed with a nail.",
    "Wires": "Fixed with wires.",
    "Screws": "Fixed with screws.",
    "External fixator": "External fixator applied.",
    "Position satisfactory": "The position on the final pictures is satisfactory.",
    "Implants in place": "The implants are in place on the final pictures.",
}


def procedures_in(room: str) -> list[Procedure]:
    return [p for p in PROCEDURES.values() if p.room == room]


def toggle_finding(chosen: list[str], option: str) -> list[str]:
    """Tap a finding chip. "Normal" clears the others and they clear "Normal"."""
    if option == "Normal":
        return [] if "Normal" in chosen else ["Normal"]
    if option in chosen:
        return [o for o in chosen if o != option]
    return [o for o in chosen if o != "Normal"] + [option]


def sentence_for(chosen: list[str]) -> str:
    return " ".join(SENTENCES[o] for o in chosen)
