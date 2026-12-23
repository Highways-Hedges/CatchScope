"""Drawing helpers: icons, organ drawings, theme scenes and octagon pictures."""

from __future__ import annotations

import math
from functools import cache, lru_cache

from PySide6.QtCore import QByteArray, QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPainterPath, QPixmap, QPolygonF
from PySide6.QtSvg import QSvgRenderer

from catchscope.organs import Procedure
from catchscope.theme import THEMES, Theme

ICONS = {
    "home": "M4 11l8-7 8 7v8a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 19zM9.5 20.5v-6h5v6",
    "lib": "M4 6.5h16v13H4zM6.5 3.5h11M8 16l3-4 2.5 3 1.5-1.5L17 16",
    "cog": "M4 7h9M18 7h2M4 17h2M11 17h9M15.5 4.5a2.5 2.5 0 1 0 0 5a2.5 2.5 0 1 0 0-5M8.5 14.5a2.5 2.5 0 1 0 0 5a2.5 2.5 0 1 0 0-5",
    "pal": "M12 3.5a8.5 8.5 0 1 0 0 17c1.7 0 2.2-1.2 1.5-2.4-.8-1.5.2-3.1 2-3.1h2.2c1.7 0 2.8-1.3 2.8-3 0-4.7-3.8-8.5-8.5-8.5M8 9.5v.01M12 7.5v.01M16 9.5v.01M7.5 14v.01",
    "next": "M5 12h13M12.5 6.5L18 12l-5.5 5.5",
    "plus": "M12 5v14M5 12h14",
    "who": "M12 4a4 4 0 1 0 0 8a4 4 0 1 0 0-8M4.5 20.5c.8-4 3.7-6 7.5-6s6.7 2 7.5 6",
    "cam": "M4 8h3.5L9 5.5h6L16.5 8H20v11H4zM12 10a3.4 3.4 0 1 0 0 6.8a3.4 3.4 0 1 0 0-6.8",
    "star": "M12 3.5l2.6 5.4 5.9.8-4.3 4.1 1 5.9-5.2-2.8-5.2 2.8 1-5.9-4.3-4.1 5.9-.8z",
    "pen": "M4 20l1-4.5L16 4.5l3.5 3.5L8.5 19zM13.5 7l3.5 3.5",
    "out": "M12 15V4M7.5 8L12 3.5 16.5 8M4.5 13.5v6h15v-6",
    "pause": "M8.5 5.5v13M15.5 5.5v13",
    "link": "M9.5 14.5l5-5M11 7l1.5-1.5a4 4 0 0 1 6 6L17 13M13 17l-1.5 1.5a4 4 0 0 1-6-6L7 11",
    "bin": "M5 7h14M9.5 7V4.5h5V7M7 7l1 13h8l1-13",
    "find": "M10.5 4.5a6 6 0 1 0 0 12a6 6 0 1 0 0-12M15 15l5 5",
    "usb": "M8 9V3.5h8V9M6.5 9h11v7a5 5 0 0 1-11 0zM10.5 6v.01M13.5 6v.01",
    "disc": "M12 3.5a8.5 8.5 0 1 0 0 17a8.5 8.5 0 1 0 0-17M12 9.5a2.5 2.5 0 1 0 0 5a2.5 2.5 0 1 0 0-5M6.5 12A5.5 5.5 0 0 1 12 6.5",
    "print": "M7 9V4h10v5M7 17H4V9h16v8h-3M7 14h10v6H7z",
    "hosp": "M5 20.5V6h14v14.5M3 20.5h18M12 8.5v5M9.5 11h5M10 20.5v-4h4v4",
    "pedal": "M4 18h16M5 15l13-5 1 3-12 4.5M9 13V8",
    "disk": "M4 13l2.5-8h11L20 13v6H4zM4 13h16M16.5 16v.01",
    "ok": "M5 12.5l4.5 4.5L19 7.5",
}

OCT_ASPECT = 1.2


def _render(svg: str, size: QSize, dpr: float = 2.0) -> QPixmap:
    pix = QPixmap(size * dpr)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    QSvgRenderer(QByteArray(svg.encode())).render(painter, QRectF(0, 0, pix.width(), pix.height()))
    painter.end()
    pix.setDevicePixelRatio(dpr)
    return pix


def icon_svg(name: str, colour: str, width: float = 1.8, fill: str = "none") -> str:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
        f'<path d="{ICONS[name]}" fill="{fill}" stroke="{colour}" stroke-width="{width}" '
        'stroke-linecap="round" stroke-linejoin="round"/></svg>'
    )


@lru_cache(maxsize=512)
def icon_pixmap(
    name: str, colour: str, size: int = 22, width: float = 1.8, fill: str = "none"
) -> QPixmap:
    return _render(icon_svg(name, colour, width, fill), QSize(size, size))


def icon(name: str, colour: str, checked_colour: str | None = None, size: int = 22) -> QIcon:
    ic = QIcon()
    ic.addPixmap(icon_pixmap(name, colour, size), QIcon.Mode.Normal, QIcon.State.Off)
    ic.addPixmap(icon_pixmap(name, colour, size), QIcon.Mode.Disabled, QIcon.State.Off)
    if checked_colour:
        ic.addPixmap(icon_pixmap(name, checked_colour, size), QIcon.Mode.Normal, QIcon.State.On)
    return ic


def logo_pixmap(t: Theme, size: int = 50) -> QPixmap:
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48">'
        f'<path d="M15 3h18l12 12v18L33 45H15L3 33V15z" fill="{t.pri}"/>'
        f'<path d="M31.5 17.5A10.5 10.5 0 1 0 31.5 30.5" fill="none" stroke="{t.prii}" '
        'stroke-width="5" stroke-linecap="round"/>'
        f'<circle cx="33" cy="24" r="4" fill="{t.acc}"/></svg>'
    )
    return _render(svg, QSize(size, size))


# ---------------------------------------------------------------- octagons


def oct_path(rect: QRectF) -> QPainterPath:
    x, y, w, h = rect.x(), rect.y(), rect.width(), rect.height()
    pts = [(0.13, 0), (0.87, 0), (1, 0.15), (1, 0.85), (0.87, 1), (0.13, 1), (0, 0.85), (0, 0.15)]
    path = QPainterPath()
    path.addPolygon(QPolygonF([QPointF(x + px * w, y + py * h) for px, py in pts]))
    path.closeSubpath()
    return path


def crop_to_aspect(image: QImage, aspect: float = OCT_ASPECT) -> QImage:
    w, h = image.width(), image.height()
    if w / h > aspect:
        nw = round(h * aspect)
        return image.copy((w - nw) // 2, 0, nw, h)
    nh = round(w / aspect)
    return image.copy(0, (h - nh) // 2, w, nh)


def oct_pixmap(image: QImage, width: int, aspect: float = OCT_ASPECT, dpr: float = 2.0) -> QPixmap:
    """A picture cut to the octagon shape used for every thumbnail."""
    height = round(width / aspect)
    pix = QPixmap(round(width * dpr), round(height * dpr))
    pix.fill(Qt.GlobalColor.transparent)
    if not image.isNull():
        painter = QPainter(pix)
        painter.setRenderHints(
            QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform
        )
        rect = QRectF(0, 0, pix.width(), pix.height())
        painter.setClipPath(oct_path(rect))
        painter.drawImage(rect, crop_to_aspect(image, aspect))
        painter.end()
    pix.setDevicePixelRatio(dpr)
    return pix


# ------------------------------------------------------------ organ drawing


def organ_svg(proc: Procedure, *, mode: str, t: Theme) -> str:
    """mode "map": outlined organ for the view map. mode "card": tinted organ."""
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 260 380">']
    cap = 'fill="none" stroke-linecap="round" stroke-linejoin="round"'
    if mode == "map":
        for d, w in proc.tubes:
            parts.append(f'<path d="{d}" {cap} stroke="{t.line}" stroke-width="{w + 6}"/>')
        for d in proc.fills:
            parts.append(f'<path d="{d}" fill="{t.soft}" stroke="{t.line}" stroke-width="3"/>')
        for d, w in proc.tubes:
            parts.append(f'<path d="{d}" {cap} stroke="{t.soft}" stroke-width="{w}"/>')
    else:
        for d in proc.fills:
            parts.append(f'<path d="{d}" fill="{t.pri}" opacity="0.55"/>')
        for d, w in proc.tubes:
            parts.append(
                f'<path d="{d}" {cap} stroke="{t.pri}" stroke-width="{w}" opacity="0.85"/>'
            )
    parts.append("</svg>")
    return "".join(parts)


def organ_pixmap(proc: Procedure, t: Theme, height: int, mode: str = "card") -> QPixmap:
    return _render(organ_svg(proc, mode=mode, t=t), QSize(round(height * 260 / 380), height))


# ------------------------------------------------------------- theme scenes


def _circ(x: float, y: float, r: float) -> str:
    return f"M{x - r:.1f} {y:.1f}a{r:.1f} {r:.1f} 0 1 0 {2 * r:.1f} 0a{r:.1f} {r:.1f} 0 1 0 {-2 * r:.1f} 0z"


def _rnd(seed: int):
    state = [seed]

    def nxt() -> float:
        state[0] = (state[0] * 16807) % 2147483647
        return state[0] / 2147483647

    return nxt


def _flower(x, y, r, n) -> str:
    d = ""
    for k in range(n):
        a = k / n * 6.283
        d += _circ(x + math.cos(a) * r * 0.72, y + math.sin(a) * r * 0.72, r * 0.36)
    return d + _circ(x, y, r * 0.74)


def _ridge(y, amp, seed, step) -> str:
    r = _rnd(seed)
    d = f"M0 260V{y}"
    for x in range(0, 1201, step):
        d += f"L{x} {y - r() * amp - math.sin(x / 190 + seed) * amp * 0.6:.0f}"
    return d + "V260z"


def _wave(y, a, length, p) -> str:
    d = f"M0 260V{y}"
    for x in range(0, 1201, 20):
        d += f"L{x} {y + math.sin(x / length + p) * a:.1f}"
    return d + "V260z"


def _tree(x, y, h) -> str:
    d = ""
    for k in range(5):
        w = h * (0.1 + k * 0.055)
        top = y - h + k * h * 0.17
        d += f"M{x} {top:.0f}L{x + w:.0f} {top + h * 0.28:.0f}H{x - w:.0f}z"
    return d + f"M{x - 3} {y - 8}h6v12h-6z"


def _scene_theatre():
    o = [
        ("M850 40L560 260H1190L1010 40z", "#5fd4c4", 0.1),
        ("M880 60L700 260H1080L980 60z", "#c9fff3", 0.13),
        ("M1040 0h14v40h-14z", "#0a1519", 1),
        ("M790 34q0-26 40-26h210q40 0 40 26v14q0 26-40 26H830q-40 0-40-26z", "#0a1519", 1),
    ]
    for k, x in enumerate((835, 885, 935, 985, 1035)):
        o.append((_circ(x, 42, 19), "#dffcf5", 1))
        o.append((_circ(x, 42, 11), "#f4b860" if k == 2 else "#5fd4c4", 0.8))
    o.append(("M0 260V238H1200V260z", "#0a1519", 0.5))
    return o


def _scene_daylight():
    o = [
        (_circ(960, 150, 150), "#fff", 0.35),
        (_circ(960, 150, 104), "#fff", 0.5),
        (_circ(960, 150, 64), "#ffb238", 1),
    ]
    for x, y, s in ((700, 74, 1), (1090, 66, 1.2), (800, 122, 0.7)):
        d = (
            _circ(x, y, 24 * s)
            + _circ(x + 30 * s, y - 10 * s, 30 * s)
            + _circ(x + 64 * s, y, 24 * s)
            + f"M{x} {y}v{24 * s}h{64 * s}v{-24 * s}z"
        )
        o.append((d, "#fff", 0.95))
    o += [
        (_wave(196, 14, 150, 1), "#7db7f0", 1),
        (_wave(216, 12, 110, 3), "#4b8de4", 1),
        (_wave(238, 9, 90, 0), "#1c5bd0", 1),
    ]
    return o


def _scene_marigold():
    o = [(_circ(1010, 130, 190), "#ffd166", 0.6)]
    for k, x in enumerate((620, 720, 820, 920, 1020, 1120)):
        n = (3, 4, 5, 4, 5, 3)[k]
        o.append((f"M{x - 1} 0h3v{n * 44}h-3z", "#3f6a12", 1))
        for j in range(n):
            y = 24 + j * 44
            odd = (j + k) % 2
            o.append((_flower(x, y, 25, 11), "#f0590c" if odd else "#ffe14a", 1))
            o.append((_flower(x, y, 15, 8), "#ff8a1e" if odd else "#ffb000", 1))
            o.append((_circ(x, y, 5), "#8a2b00", 0.7))
    return o


def _scene_deodar():
    o = [
        (_circ(980, 70, 40), "#fbf3c8", 1),
        (_circ(980, 70, 66), "#fbf3c8", 0.16),
        (_ridge(150, 60, 7, 80), "#4d8a7c", 0.8),
        (_ridge(190, 40, 21, 60), "#2f6a56", 1),
    ]
    r = _rnd(31)
    a = b = ""
    for x in range(540, 1220, 34):
        a += _tree(x + int(r() * 14), 246, int(78 + r() * 50))
    for x in range(580, 1220, 62):
        b += _tree(x + int(r() * 22), 266, int(112 + r() * 56))
    o += [(a, "#1f5040", 1), (b, "#0f2c20", 1), ("M0 260V250Q600 232 1200 248V260z", "#0f2c20", 1)]
    return o


def _scene_rosewater():
    o = []

    def leaf(x, y, w, h):
        o.append(
            (
                f"M{x} {y}Q{x + w * 0.5} {y - h} {x + w} {y}Q{x + w * 0.5} {y + h} {x} {y}z",
                "#5f7d5c",
                1,
            )
        )

    def rose(x, y, s):
        cols = ("#a8325f", "#c94d77", "#e27392", "#f29bb0", "#a8325f")
        for j, k in enumerate((1, 0.8, 0.6, 0.4, 0.18)):
            n = 6 if j < 3 else 4
            d = ""
            for q in range(n):
                ang = q / n * 6.283 + j * 0.55
                d += _circ(
                    x + math.cos(ang) * s * k * 0.52, y + math.sin(ang) * s * k * 0.52, s * k * 0.52
                )
            o.append((d, cols[j], 1))

    leaf(640, 226, 130, 34)
    leaf(850, 96, 120, 30)
    leaf(1060, 210, 150, 38)
    leaf(770, 236, 120, 30)
    rose(790, 178, 66)
    rose(960, 118, 92)
    rose(1110, 190, 76)
    rose(1130, 46, 48)
    r = _rnd(5)
    for _ in range(9):
        x, y = int(560 + r() * 330), int(14 + r() * 110)
        o.append((f"M{x} {y}q10-13 22 0q-9 14-22 0z", "#c94d77", 0.75))
    return o


def _scene_reef():
    o = [
        ("M760 0L640 260H760L840 0zM960 0L900 260H1040L1030 0z", "#9fe9ff", 0.13),
        (_wave(226, 14, 120, 2), "#163a7e", 1),
    ]

    def coral(x, y, s, f):
        d = ""
        for k, h in ((-22, 70), (-8, 100), (8, 84), (23, 60)):
            cx, ch, w = x + k * s, h * s, 7 * s
            d += f"M{cx - w} {y}V{y - ch}a{w} {w} 0 0 1 {2 * w} 0V{y}z"
        o.append((d, f, 1))

    def fish(x, y, s, f):
        o.append(
            (
                f"M{x} {y}q{26 * s} {-26 * s} {56 * s} 0q{-30 * s} {26 * s} {-56 * s} 0z"
                f"M{x + 50 * s} {y}l{20 * s} {-14 * s}v{28 * s}z",
                f,
                1,
            )
        )
        o.append((_circ(x + 13 * s, y - 3 * s, 3 * s), "#131443", 1))

    coral(700, 256, 1, "#ff957f")
    coral(820, 262, 0.75, "#c77dff")
    coral(1000, 258, 1.25, "#ff957f")
    coral(1130, 262, 1, "#ffd166")
    fish(760, 80, 1.1, "#ffd166")
    fish(890, 128, 0.9, "#66e3e6")
    fish(1050, 70, 1.4, "#ff957f")
    fish(660, 146, 0.7, "#66e3e6")
    r = _rnd(77)
    for _ in range(14):
        o.append(
            (_circ(int(600 + r() * 580), int(20 + r() * 180), int(3 + r() * 6)), "#d9f7ff", 0.35)
        )
    o.append((_wave(246, 6, 80, 0), "#131443", 1))
    return o


_SCENES = {
    "theatre": _scene_theatre,
    "daylight": _scene_daylight,
    "marigold": _scene_marigold,
    "deodar": _scene_deodar,
    "rosewater": _scene_rosewater,
    "reef": _scene_reef,
}


@cache
def scene_renderer(key: str) -> QSvgRenderer:
    """The little picture that gives each theme its character (1200 x 260)."""
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 260">']
    for d, fill, opacity in _SCENES[key]():
        parts.append(f'<path d="{d}" fill="{fill}" opacity="{opacity}"/>')
    parts.append("</svg>")
    return QSvgRenderer(QByteArray("".join(parts).encode()))


def paint_scene(painter: QPainter, rect: QRectF, key: str, radius: float = 24.0) -> None:
    """Fill ``rect`` with the theme's scene, anchored bottom right, like a cover photo."""
    t = THEMES[key]
    clip = QPainterPath()
    clip.addRoundedRect(rect, radius, radius)
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setClipPath(clip)
    painter.fillRect(rect, QColor(t.scene))
    scale = max(rect.width() / 1200, rect.height() / 260)
    w, h = 1200 * scale, 260 * scale
    scene_renderer(key).render(painter, QRectF(rect.right() - w, rect.bottom() - h, w, h))
    painter.restore()
