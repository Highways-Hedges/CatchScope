"""Procedures: the organ drawing, the views to photograph, and report choices.

DRAFT CLINICAL CONTENT. The gastroscopy map follows the usual photo stations.
The colonoscopy, bronchoscopy and laparoscopy maps, and every ready-made
report sentence, are first drafts that a consultant must check and correct
before clinical use.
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

    @property
    def views_label(self) -> str:
        return f"{len(self.sites)} views"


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
}


def toggle_finding(chosen: list[str], option: str) -> list[str]:
    """Tap a finding chip. "Normal" clears the others and they clear "Normal"."""
    if option == "Normal":
        return [] if "Normal" in chosen else ["Normal"]
    if option in chosen:
        return [o for o in chosen if o != option]
    return [o for o in chosen if o != "Normal"] + [option]


def sentence_for(chosen: list[str]) -> str:
    return " ".join(SENTENCES[o] for o in chosen)
