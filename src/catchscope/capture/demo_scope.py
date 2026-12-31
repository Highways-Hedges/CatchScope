"""A made-up endoscope picture for trying the app without a camera.

It is drawn, not filmed: a lit tube with folds that drifts gently. It changes
its look to suit the view chosen on the view map. No patient is shown.

In the X-ray rooms the drawn picture is grey instead: vessels that fill with
contrast for an angiogram, a bone with its implants for the C-arm.
"""

from __future__ import annotations

import math

from PySide6.QtCore import QObject, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QRadialGradient

from catchscope.capture.source import FrameSource, SourceInfo
from catchscope.organs import Look


def paint_lumen(painter: QPainter, rect: QRectF, look: Look, t: float, seed: int = 0) -> None:
    w, h = rect.width(), rect.height()
    r, g, b = look.c
    base = QColor(r, g, b)
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setClipRect(rect)
    painter.fillRect(rect, base.lighter(108))
    wob_x = math.sin(t * 0.7 + seed) * 0.07
    wob_y = math.cos(t * 0.53 + seed * 1.3) * 0.06
    half = min(w, h) / 2
    for hx, hy, strength in look.holes:
        centre = QPointF(
            rect.center().x() + (hx + wob_x) * half, rect.center().y() + (hy + wob_y) * half
        )
        reach = half * 1.5 * strength
        # Folds: rings round the opening, drifting outward, lighter then darker.
        painter.setBrush(Qt.BrushStyle.NoBrush)
        rings = max(2, look.folds)
        for i in range(rings):
            phase = (i + (t * 0.12 + seed * 0.37) % 1.0) / rings
            rad = reach * (0.22 * look.k + phase * 1.05)
            alpha = int(150 * look.amp * (1 - phase) + 20)
            squash = 1 + 0.12 * math.sin(i * 2.1 + seed)
            for colour, off in ((base.darker(150), 0.0), (base.lighter(135), rad * 0.07)):
                colour.setAlpha(alpha)
                painter.setPen(QPen(colour, max(2.0, reach * 0.045)))
                painter.drawEllipse(centre + QPointF(off, off * 0.6), rad, rad / squash)
        # The dark opening, with light falling off toward it.
        grad = QRadialGradient(centre, reach)
        grad.setColorAt(0.0, QColor(28, 8, 8))
        grad.setColorAt(min(0.9, 0.16 * look.k), QColor(60, 16, 14, 235))
        grad.setColorAt(min(0.95, 0.42 * look.k + 0.1), QColor(r // 2, g // 3, b // 3, 110))
        grad.setColorAt(1.0, QColor(r, g, b, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(grad)
        painter.drawEllipse(centre, reach, reach)
    # Wet highlights.
    painter.setPen(Qt.PenStyle.NoPen)
    for i in range(5):
        a = i * 2.4 + seed * 1.7
        px = rect.center().x() + math.cos(a + t * 0.21) * half * (0.55 + 0.25 * math.sin(i * 1.9))
        py = rect.center().y() + math.sin(a * 1.3 + t * 0.17) * half * (0.5 + 0.2 * math.cos(i))
        size = half * (0.05 + 0.03 * math.sin(i * 3.1 + seed))
        glow = QRadialGradient(QPointF(px, py), size * 2.2)
        glow.setColorAt(0, QColor(255, 250, 240, 170))
        glow.setColorAt(1, QColor(255, 250, 240, 0))
        painter.setBrush(glow)
        painter.drawEllipse(QPointF(px, py), size * 2.2, size * 1.4)
    if look.scope:  # looking back: the scope's own shaft is in the picture
        x = rect.left() + w * 0.56 + wob_x * 40
        for width, colour in ((0.14, "#0b0b0d"), (0.09, "#1d1e22"), (0.028, "#3a3c43")):
            painter.setPen(
                QPen(QColor(colour), w * width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            )
            painter.drawLine(
                QPointF(x + w * 0.12, rect.top() - 20), QPointF(x - w * 0.02, rect.top() + h * 0.52)
            )
    painter.restore()


def _grey(v: float, alpha: int = 255) -> QColor:
    v = max(0, min(255, round(v)))
    return QColor(v, v, v, alpha)


def _round_pen(colour: QColor, width: float) -> QPen:
    return QPen(
        colour, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin
    )


def _part_of(path: QPainterPath, upto: float) -> QPainterPath:
    """The start of a path, as far as the contrast has reached."""
    out = QPainterPath(path.pointAtPercent(0))
    steps = 24
    for i in range(1, steps + 1):
        out.lineTo(path.pointAtPercent(min(1.0, upto) * i / steps))
    return out


def paint_xray(painter: QPainter, rect: QRectF, look: Look, t: float, seed: int = 0) -> None:
    """A drawn X-ray picture, in grey only, inside the round field of the machine."""
    w, h = rect.width(), rect.height()
    half = min(w, h) / 2
    centre = rect.center()
    base = look.c[0]
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setClipRect(rect)
    painter.fillRect(rect, _grey(0))
    field = QPainterPath()
    field.addEllipse(centre, half * 0.97, half * 0.97)
    painter.setClipPath(field, Qt.ClipOperation.IntersectClip)
    glow = QRadialGradient(centre, half)
    glow.setColorAt(0.0, _grey(base * 1.18))
    glow.setColorAt(0.75, _grey(base))
    glow.setColorAt(1.0, _grey(base * 0.55))
    painter.fillRect(rect, glow)
    painter.translate(centre)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    if look.kind == "bone":
        _paint_bone(painter, half, look)
    else:
        _paint_vessels(painter, half, look, t, seed)
    painter.restore()


def _paint_vessels(painter: QPainter, half: float, look: Look, t: float, seed: int) -> None:
    bend = look.k * half * 0.35
    sway = math.sin(t * 1.1 + seed) * half * 0.015  # the heartbeat moves the picture a little
    reached = min(1.0, 0.35 + (t * 0.22 + seed * 0.31) % 1.0)
    trunk = QPainterPath(QPointF(-bend * 0.4 + sway, -half * 0.8))
    trunk.cubicTo(
        QPointF(bend + sway, -half * 0.3),
        QPointF(-bend * 0.6 + sway, half * 0.25),
        QPointF(bend * 0.5 + sway, half * 0.78),
    )
    # The catheter: a thin sharp line coming in from the edge to where the vessel starts.
    painter.setPen(_round_pen(_grey(22), max(1.5, half * 0.012)))
    start = trunk.pointAtPercent(0)
    painter.drawLine(QPointF(start.x() - half * 0.5, -half), start)
    dark = _grey(look.c[0] * 0.22)
    painter.setPen(_round_pen(dark, half * 0.07))
    painter.drawPath(_part_of(trunk, reached))
    for i in range(max(0, look.folds)):
        at = (i + 1) / (look.folds + 1)
        if at > reached:
            break
        side = 1 if i % 2 == 0 else -1
        a = trunk.pointAtPercent(at)
        reach = half * (0.5 - 0.06 * i)
        branch = QPainterPath(a)
        branch.cubicTo(
            a + QPointF(side * reach * 0.4, reach * 0.05),
            a + QPointF(side * reach * 0.8, reach * 0.25),
            a + QPointF(side * reach, reach * (0.55 + 0.1 * math.sin(seed + i))),
        )
        painter.setPen(_round_pen(dark, half * max(0.018, 0.045 - 0.006 * i)))
        painter.drawPath(_part_of(branch, (reached - at) / max(0.05, 1 - at) + 0.25))


def _paint_bone(painter: QPainter, half: float, look: Look) -> None:
    """A long bone. ``folds``: 0 a fresh fracture, 1 a guide wire, 2 or more a plate and screws."""
    painter.rotate(8 * look.k)
    wide = half * 0.3
    bone, edge = _grey(look.c[0] * 2.0), _grey(look.c[0] * 2.4)
    gap = half * (0.05 if look.folds < 2 else 0.012)
    shift = half * (0.07 if look.folds < 1 else 0.0)
    for top, bottom, dx in ((-half * 1.1, -gap, shift), (gap, half * 1.1, 0.0)):
        shaft = QRectF(-wide / 2 + dx, top, wide, bottom - top)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(bone)
        painter.drawRect(shaft)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(edge, wide * 0.16))  # the hard outer wall of the bone is brighter
        painter.drawLine(shaft.topLeft(), shaft.bottomLeft())
        painter.drawLine(shaft.topRight(), shaft.bottomRight())
    metal = _grey(250)
    if look.folds == 1:
        painter.setPen(_round_pen(metal, max(1.5, half * 0.014)))
        painter.drawLine(QPointF(wide * 0.1, -half), QPointF(-wide * 0.05, half * 0.45))
    elif look.folds >= 2:
        length = half * 1.0
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(metal)
        painter.drawRoundedRect(
            QRectF(wide / 2, -length / 2, wide * 0.2, length), wide * 0.08, wide * 0.08
        )
        painter.setPen(_round_pen(metal, wide * 0.1))
        for i in range(look.folds):
            y = -length / 2 + length * (i + 0.5) / look.folds
            painter.drawLine(QPointF(wide * 0.62, y), QPointF(-wide * 0.5, y + wide * 0.06))


def paint_demo(painter: QPainter, rect: QRectF, look: Look, t: float, seed: int = 0) -> None:
    """The drawn picture for a view: an endoscope's, or an X-ray machine's."""
    (paint_lumen if look.kind == "lumen" else paint_xray)(painter, rect, look, t, seed)


def demo_image(look: Look, width: int = 480, t: float = 2.0, seed: int = 0) -> QImage:
    """One still demo picture, used for sample cases."""
    height = round(width / 1.2)
    image = QImage(width, height, QImage.Format.Format_RGB32)
    painter = QPainter(image)
    paint_demo(painter, QRectF(0, 0, width, height), look, t, seed)
    painter.end()
    return image


class DemoScopeCamera(FrameSource):
    """Sends the drawn endoscope picture, 25 times a second."""

    def __init__(
        self, width: int = 960, height: int = 800, fps: float = 25.0, parent: QObject | None = None
    ) -> None:
        super().__init__(parent)
        self._info = SourceInfo("Demo picture", width, height, fps)
        self._look = Look()
        self._t = 3.0
        self._timer = QTimer(self)
        self._timer.setInterval(round(1000 / fps))
        self._timer.timeout.connect(self._tick)

    def info(self) -> SourceInfo:
        return self._info

    def set_look(self, look: Look) -> None:
        self._look = look

    def start(self) -> None:
        self._timer.start()

    def stop(self) -> None:
        self._timer.stop()

    def is_running(self) -> bool:
        return self._timer.isActive()

    def render_frame(self) -> QImage:
        image = QImage(self._info.width, self._info.height, QImage.Format.Format_RGB32)
        painter = QPainter(image)
        paint_demo(painter, QRectF(0, 0, image.width(), image.height()), self._look, self._t)
        painter.end()
        return image

    def _tick(self) -> None:
        self._t += 1 / self._info.fps
        self.frame_ready.emit(self.render_frame())
