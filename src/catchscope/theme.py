"""Themes: six sets of matching colours, and the style sheet built from them.

The area around the live picture is always black and red is used only for
recording, in every theme, so colours in the picture always look the same.
"""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QObject, QSettings, Signal
from PySide6.QtGui import QColor

REC = "#d62f35"
STAGE = "#08090a"
DEFAULT_THEME = "theatre"
FONT_FAMILY = "Anek Latin"


@dataclass(frozen=True)
class Theme:
    key: str
    name: str
    blurb: str
    bg: str
    rail: str
    rink: str
    panel: str
    p2: str
    line: str
    ink: str
    mut: str
    pri: str
    prii: str
    acc: str
    acci: str
    soft: str
    scene: str
    ok: str
    dark: bool

    def color(self, token: str) -> QColor:
        return QColor(getattr(self, token))


def _t(key, name, blurb, dark, *c) -> Theme:
    names = "bg rail rink panel p2 line ink mut pri prii acc acci soft scene ok".split()
    return Theme(key=key, name=name, blurb=blurb, dark=dark, **dict(zip(names, c, strict=True)))


THEMES: dict[str, Theme] = {
    t.key: t
    for t in (
        _t(
            "theatre",
            "Theatre",
            "Calm and dark, for a dim room",
            True,
            "#0f1c22",
            "#0a1519",
            "#a9c0c4",
            "#182a31",
            "#21373f",
            "#33505a",
            "#edf5f5",
            "#a5bcc0",
            "#5fd4c4",
            "#05241f",
            "#f4b860",
            "#2b1a00",
            "#1d4045",
            "#13323a",
            "#7bdc9b",
        ),
        _t(
            "daylight",
            "Daylight",
            "Bright and crisp, for the desk",
            False,
            "#e6eef7",
            "#ffffff",
            "#4b6078",
            "#ffffff",
            "#f1f5fb",
            "#cfdbe8",
            "#12253b",
            "#4d6178",
            "#1c5bd0",
            "#ffffff",
            "#ffb238",
            "#2b1700",
            "#dbe7fd",
            "#bfe0fb",
            "#17734a",
        ),
        _t(
            "marigold",
            "Marigold",
            "Warm and festive",
            False,
            "#ffdf8a",
            "#7c1a40",
            "#ffd6c2",
            "#fffaf0",
            "#fff0cb",
            "#ecd08a",
            "#3c1424",
            "#74434f",
            "#b01e4e",
            "#ffffff",
            "#ff9a16",
            "#3a1600",
            "#ffdcd2",
            "#ffb52e",
            "#3f6a12",
        ),
        _t(
            "deodar",
            "Deodar",
            "Deep forest at dusk",
            True,
            "#153126",
            "#0d231a",
            "#b4cdb9",
            "#1f4233",
            "#28503f",
            "#3d6b55",
            "#f1f7e8",
            "#b7cfbc",
            "#dbe67a",
            "#212b00",
            "#ffa584",
            "#3a1200",
            "#35573a",
            "#2c5f57",
            "#a4e58c",
        ),
        _t(
            "rosewater",
            "Rosewater",
            "Soft pink and plum",
            False,
            "#f7dfe5",
            "#5b2a5e",
            "#ecd0e6",
            "#fffafb",
            "#fbecf0",
            "#e8c5cf",
            "#381831",
            "#74506b",
            "#7d3785",
            "#ffffff",
            "#f58a9b",
            "#3b0714",
            "#f0d9f0",
            "#f4b8c4",
            "#2d6b52",
        ),
        _t(
            "reef",
            "Reef",
            "Playful, under the sea",
            True,
            "#1b1d55",
            "#131443",
            "#bfc2f0",
            "#282b72",
            "#333788",
            "#4c50a4",
            "#f4f4ff",
            "#c0c3ee",
            "#ff957f",
            "#3a0c00",
            "#66e3e6",
            "#00292c",
            "#4a3a7c",
            "#1f4d96",
            "#7fe9b4",
        ),
    )
}


def contrast(a: str, b: str) -> float:
    """WCAG contrast ratio between two colours."""

    def lum(c: str) -> float:
        q = QColor(c)
        parts = []
        for v in (q.redF(), q.greenF(), q.blueF()):
            parts.append(v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4)
        return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]

    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def settings() -> QSettings:
    return QSettings(
        QSettings.Format.IniFormat, QSettings.Scope.UserScope, "CatchScope", "CatchScope"
    )


class ThemeManager(QObject):
    """Holds the chosen theme and the theme on screen right now.

    The two differ only while the camera is on with "dim the screen" switched
    on: then Theatre is shown and the chosen theme comes back afterwards.
    """

    changed = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        s = settings()
        key = str(s.value("theme", DEFAULT_THEME))
        self._chosen = key if key in THEMES else DEFAULT_THEME
        self._dim = str(s.value("dim_while_capturing", "false")).lower() == "true"
        self._capturing = False

    @property
    def chosen(self) -> str:
        return self._chosen

    @property
    def dim_while_capturing(self) -> bool:
        return self._dim

    @property
    def shown(self) -> str:
        return "theatre" if (self._dim and self._capturing) else self._chosen

    @property
    def t(self) -> Theme:
        return THEMES[self.shown]

    def choose(self, key: str) -> None:
        if key not in THEMES:
            raise ValueError(f"no theme called {key!r}")
        if key == self._chosen:
            return
        before = self.shown
        self._chosen = key
        settings().setValue("theme", key)
        if self.shown != before:
            self.changed.emit()

    def set_dim_while_capturing(self, on: bool) -> None:
        if on == self._dim:
            return
        before = self.shown
        self._dim = on
        settings().setValue("dim_while_capturing", "true" if on else "false")
        if self.shown != before:
            self.changed.emit()

    def set_capturing(self, on: bool) -> None:
        if on == self._capturing:
            return
        before = self.shown
        self._capturing = on
        if self.shown != before:
            self.changed.emit()


def style_sheet(t: Theme) -> str:
    hover = "rgba(255,255,255,0.12)" if t.dark else "rgba(0,0,0,0.06)"
    return f"""
* {{ font-family: '{FONT_FAMILY}', 'Segoe UI', sans-serif; font-size: 16px; color: {t.ink}; outline: 0; }}
QWidget#root {{ background: {t.bg}; }}
QWidget#rail {{ background: {t.rail}; }}
QFrame[panel="true"] {{ background: {t.panel}; border-radius: 20px; }}
QFrame[panel="soft"] {{ background: {t.soft}; border-radius: 20px; }}
QFrame[panel="inset"] {{ background: {t.soft}; border-radius: 16px; }}
QFrame[panel="card"] {{ background: {t.panel}; border-radius: 18px; }}
QFrame[panel="pop"] {{ background: {t.panel}; border-radius: 20px; border: 1px solid {t.line}; }}
QLabel {{ background: transparent; }}
QLabel[role="mut"] {{ color: {t.mut}; font-size: 15px; }}
QLabel[role="h1"] {{ font-size: 28px; font-weight: 700; }}
QLabel[role="h2"] {{ font-size: 21px; font-weight: 700; }}
QLabel[role="big"] {{ font-size: 34px; font-weight: 800; }}
QLabel[role="strong"] {{ font-weight: 700; }}
QLabel[role="pill-wait"] {{ background: {t.soft}; color: {t.ink}; border-radius: 15px; padding: 4px 13px; font-size: 15px; font-weight: 600; }}
QLabel[role="pill-due"] {{ background: {t.acc}; color: {t.acci}; border-radius: 15px; padding: 4px 13px; font-size: 15px; font-weight: 600; }}
QLabel[role="pill-done"] {{ color: {t.mut}; padding: 4px 13px; font-size: 15px; font-weight: 600; }}
QLabel[role="avatar"] {{ background: {t.acc}; color: {t.acci}; border-radius: 22px; font-weight: 700; }}
QLabel[role="toast"] {{ background: {t.ink}; color: {t.bg}; border-radius: 16px; padding: 12px 20px; font-weight: 600; }}
QPushButton {{ border: 0; background: transparent; text-align: center; }}
QPushButton:focus, QToolButton:focus {{ border: 3px solid {t.acc}; }}
QPushButton[kind="b"] {{ min-height: 44px; padding: 0 20px; border-radius: 14px; background: {t.p2}; border: 1px solid {t.line}; font-weight: 600; }}
QPushButton[kind="b"]:hover {{ border-color: {t.mut}; }}
QPushButton[kind="b"]:pressed {{ padding-top: 3px; }}
QPushButton[kind="b"]:disabled {{ color: {t.mut}; }}
QPushButton[kind="p"] {{ min-height: 44px; padding: 0 22px; border-radius: 14px; background: {t.pri}; color: {t.prii}; font-weight: 700; border: 0; }}
QPushButton[kind="p"]:pressed {{ padding-top: 3px; }}
QPushButton[kind="p"]:disabled {{ background: {t.line}; color: {t.mut}; }}
QPushButton[kind="rec"] {{ min-height: 54px; padding: 0 20px; border-radius: 14px; background: {REC}; color: #ffffff; font-weight: 700; }}
QToolButton[kind="nav"] {{ border: 0; border-radius: 16px; color: {t.rink}; font-size: 13px; padding: 7px 0 5px; background: transparent; }}
QToolButton[kind="nav"]:hover {{ background: {hover}; }}
QToolButton[kind="nav"]:checked {{ background: {t.pri}; color: {t.prii}; font-weight: 600; }}
QPushButton[kind="step"] {{ min-height: 44px; padding: 0 16px; border-radius: 12px; color: {t.mut}; font-weight: 500; }}
QPushButton[kind="step"]:hover {{ background: {t.p2}; }}
QPushButton[kind="step"]:checked {{ background: {t.soft}; color: {t.ink}; font-weight: 700; }}
QPushButton[kind="chip"] {{ min-height: 42px; padding: 0 15px; border-radius: 21px; border: 1px solid {t.line}; background: {t.p2}; font-weight: 500; }}
QPushButton[kind="chip"]:checked {{ background: {t.pri}; color: {t.prii}; border-color: {t.pri}; font-weight: 700; }}
QPushButton[kind="card"] {{ border-radius: 16px; border: 2px solid {t.line}; background: {t.p2}; text-align: left; }}
QPushButton[kind="card"]:hover {{ border-color: {t.mut}; }}
QPushButton[kind="card"]:checked {{ border-color: {t.pri}; background: {t.soft}; }}
QPushButton[kind="row"] {{ border: 0; border-top: 1px solid {t.line}; border-radius: 0; text-align: left; }}
QPushButton[kind="row"]:hover {{ background: {t.p2}; }}
QPushButton[kind="plain"] {{ text-align: left; border-radius: 12px; }}
QPushButton[kind="plain"]:hover {{ background: {t.p2}; }}
QLineEdit, QComboBox, QPlainTextEdit {{ min-height: 44px; border-radius: 12px; border: 1px solid {t.line}; background: {t.p2}; padding: 0 14px; selection-background-color: {t.pri}; selection-color: {t.prii}; }}
QPlainTextEdit {{ padding: 8px 10px; }}
QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus {{ border: 2px solid {t.acc}; }}
QLineEdit[flat="panel"] {{ background: {t.panel}; }}
QComboBox::drop-down {{ border: 0; width: 28px; }}
QComboBox QAbstractItemView {{ background: {t.panel}; border: 1px solid {t.line}; selection-background-color: {t.soft}; selection-color: {t.ink}; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: 0; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {t.line}; border-radius: 4px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; height: 0; width: 0; }}
QScrollBar:horizontal {{ height: 0; }}
QTextBrowser#paper {{ background: #ffffff; color: #1b2430; border: 0; border-radius: 6px; }}
QSlider::groove:horizontal {{ height: 6px; border-radius: 3px; background: {t.line}; }}
QSlider::sub-page:horizontal {{ border-radius: 3px; background: {t.pri}; }}
QSlider::handle:horizontal {{ width: 22px; height: 22px; margin: -8px 0; border-radius: 11px; background: {t.pri}; border: 2px solid {t.panel}; }}
QSlider::handle:horizontal:focus {{ border: 2px solid {t.acc}; }}
QToolTip {{ background: {t.ink}; color: {t.bg}; border: 0; padding: 6px 10px; }}
"""
