"""Changes to the live picture: flip, grey, invert, zoom and a line of text.

What is shown is what is saved. A photo or a recording taken while one of these
is on carries the change, exactly as it looked on the screen.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass

from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen

from catchscope.theme import FONT_FAMILY, settings

MAX_ZOOM = 4.0
MAX_TEXT = 80


@dataclass
class PictureSetup:
    flip_h: bool = False
    flip_v: bool = False
    grey: bool = False
    invert: bool = False
    zoom: float = 1.0
    text: str = ""

    def __post_init__(self) -> None:
        self.zoom = min(max(float(self.zoom), 1.0), MAX_ZOOM)
        self.text = str(self.text)[:MAX_TEXT]

    @property
    def plain(self) -> bool:
        """True when the picture is passed through untouched."""
        return self == PictureSetup()

    def summary(self) -> str:
        """The changes that are on, in words, so they are never on unnoticed."""
        parts = []
        if self.flip_h:
            parts.append("flipped sideways")
        if self.flip_v:
            parts.append("flipped upside down")
        if self.grey:
            parts.append("grey")
        if self.invert:
            parts.append("inverted colours")
        if self.zoom > 1.0:
            parts.append(f"zoom {self.zoom:.1f}x")
        if self.text.strip():
            parts.append("text")
        return ", ".join(parts).capitalize()

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: object) -> PictureSetup:
        """Build from saved values. Anything missing or wrong falls back to the default."""
        if not isinstance(d, dict):
            return cls()
        base = cls()
        try:
            return cls(
                flip_h=bool(d.get("flip_h", base.flip_h)),
                flip_v=bool(d.get("flip_v", base.flip_v)),
                grey=bool(d.get("grey", base.grey)),
                invert=bool(d.get("invert", base.invert)),
                zoom=float(d.get("zoom", base.zoom)),
                text=str(d.get("text", base.text)),
            )
        except (TypeError, ValueError):
            return cls()

    def apply(self, image: QImage) -> QImage:
        """The picture with the changes made. The size stays the same."""
        if self.plain or image.isNull():
            return image
        w, h = image.width(), image.height()
        out = image
        if self.zoom > 1.0:
            cw, ch = max(2, round(w / self.zoom)), max(2, round(h / self.zoom))
            out = out.copy(QRect((w - cw) // 2, (h - ch) // 2, cw, ch)).scaled(
                w,
                h,
                Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        if self.flip_h or self.flip_v:
            out = _flip(out, self.flip_h, self.flip_v)
        if self.grey:
            out = out.convertToFormat(QImage.Format.Format_Grayscale8)
        out = out.convertToFormat(QImage.Format.Format_RGB32)
        if self.invert:
            out.invertPixels(QImage.InvertMode.InvertRgb)
        if self.text.strip():
            _write(out, self.text.strip())
        return out


def _flip(image: QImage, sideways: bool, upside_down: bool) -> QImage:
    if not hasattr(image, "flipped"):  # Qt before 6.9
        return image.mirrored(sideways, upside_down)
    if sideways:
        image = image.flipped(Qt.Orientation.Horizontal)
    if upside_down:
        image = image.flipped(Qt.Orientation.Vertical)
    return image


def _write(image: QImage, text: str) -> None:
    """Write the text along the bottom, white with a dark edge so it reads on any picture."""
    h = image.height()
    font = QFont(FONT_FAMILY)
    font.setPixelSize(max(12, h // 24))
    font.setBold(True)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setFont(font)
    margin = max(8, h // 36)
    box = QRectF(margin, margin, image.width() - 2 * margin, h - 2 * margin)
    flags = Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignHCenter
    text = painter.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, int(box.width()))
    placed = painter.boundingRect(box, flags, text)
    path = QPainterPath()
    path.addText(placed.left(), placed.bottom() - painter.fontMetrics().descent(), font, text)
    painter.setPen(QPen(QColor(0, 0, 0, 200), max(2.0, h / 220)))
    painter.setBrush(QColor("#ffffff"))
    painter.drawPath(path)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawPath(path)
    painter.end()


# ------------------------------------------------------------------ what is remembered


def _read(key: str) -> object:
    try:
        return json.loads(str(settings().value(key, "") or "null"))
    except ValueError:
        return None


def load_current() -> PictureSetup:
    return PictureSetup.from_dict(_read("picture/current"))


def save_current(setup: PictureSetup) -> None:
    settings().setValue("picture/current", json.dumps(setup.to_dict()))


@dataclass
class Profile:
    """A named set-up: how the picture is shown, and which card it is for."""

    name: str
    picture: PictureSetup
    source: tuple[str, str] | None = None  # (id, name) of the capture card, if one was in use


def load_profiles() -> list[Profile]:
    saved = _read("picture/profiles")
    out = []
    if isinstance(saved, dict):
        for name in sorted(saved, key=str.lower):
            entry = saved[name] if isinstance(saved[name], dict) else {}
            src = entry.get("source")
            ok = isinstance(src, list) and len(src) == 2
            out.append(
                Profile(
                    name=str(name),
                    picture=PictureSetup.from_dict(entry.get("picture")),
                    source=(str(src[0]), str(src[1])) if ok else None,
                )
            )
    return out


def _store(profiles: list[Profile]) -> None:
    settings().setValue(
        "picture/profiles",
        json.dumps(
            {
                p.name: {"picture": p.picture.to_dict(), "source": list(p.source or []) or None}
                for p in profiles
            }
        ),
    )


def clean_name(name: str) -> str:
    return " ".join(name.split())[:40]


def save_profile(name: str, picture: PictureSetup, source: tuple[str, str] | None) -> Profile:
    """Save under this name, replacing a profile that already has it."""
    name = clean_name(name)
    if not name:
        raise ValueError("A profile needs a name")
    profile = Profile(name, PictureSetup.from_dict(picture.to_dict()), source)
    _store([p for p in load_profiles() if p.name.lower() != name.lower()] + [profile])
    return profile


def delete_profile(name: str) -> None:
    _store([p for p in load_profiles() if p.name != name])
