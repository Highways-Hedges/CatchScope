"""Shared controls. Everything that is drawn by hand reads the theme as it paints."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import (
    Property,
    QEasingCurve,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRect,
    QRectF,
    QSize,
    Qt,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import QColor, QFont, QImage, QMouseEvent, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QAbstractButton,
    QBoxLayout,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLayout,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from catchscope import art
from catchscope.organs import Procedure
from catchscope.theme import REC, STAGE, THEMES, ThemeManager

_themes: ThemeManager | None = None
ANIMATE = True  # tests switch this off so nothing waits on an animation


def bind_themes(manager: ThemeManager) -> None:
    global _themes
    _themes = manager


def T():
    return _themes.t if _themes else THEMES["theatre"]


# ------------------------------------------------------------------ helpers


def label(
    text: str = "",
    role: str | None = None,
    wrap: bool = False,
    size: int | None = None,
    weight: int | None = None,
) -> QLabel:
    w = QLabel(text)
    if role:
        w.setProperty("role", role)
    w.setWordWrap(wrap)
    if size or weight:
        w.setStyleSheet(
            (f"font-size:{size}px;" if size else "") + (f"font-weight:{weight};" if weight else "")
        )
    w.setTextFormat(Qt.TextFormat.PlainText)
    return w


def set_icon(
    button: QAbstractButton,
    name: str,
    token: str = "ink",
    checked_token: str | None = None,
    size: int = 22,
) -> None:
    """Give a button an icon that follows the theme."""
    button.setProperty("_icon", (name, token, checked_token, size))
    _apply_icon(button)


def _apply_icon(button: QAbstractButton) -> None:
    spec = button.property("_icon")
    if not spec:
        return
    name, token, checked, size = spec
    t = T()
    button.setIcon(
        art.icon(name, getattr(t, token), getattr(t, checked) if checked else None, size)
    )
    button.setIconSize(QSize(size, size))


def refresh_icons(root: QWidget) -> None:
    for b in root.findChildren(QAbstractButton):
        _apply_icon(b)


def button(
    text: str,
    kind: str = "b",
    icon: str | None = None,
    on_click: Callable | None = None,
    checkable: bool = False,
    icon_after: bool = False,
    min_height: int | None = None,
) -> QPushButton:
    b = QPushButton(text)
    b.setProperty("kind", kind)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setCheckable(checkable)
    if icon:
        token = {"p": "prii", "step": "mut"}.get(kind, "ink")
        set_icon(b, icon, token, "ink" if kind == "step" else None)
        if icon_after:
            b.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    if min_height:
        b.setMinimumHeight(min_height)
    if on_click:
        b.clicked.connect(lambda _=False: on_click())
    return b


def panel(kind: str = "true", shadow: bool = True) -> QFrame:
    f = QFrame()
    f.setProperty("panel", kind)
    if shadow:
        add_shadow(f)
    return f


def add_shadow(w: QWidget, blur: int = 28, dy: int = 9) -> None:
    fx = QGraphicsDropShadowEffect(w)
    fx.setBlurRadius(blur)
    fx.setOffset(0, dy)
    fx.setColor(QColor(0, 0, 0, 90))
    w.setGraphicsEffect(fx)


def restyle_shadows(root: QWidget) -> None:
    alpha = 95 if T().dark else 38
    for w in [root, *root.findChildren(QWidget)]:
        fx = w.graphicsEffect()
        if isinstance(fx, QGraphicsDropShadowEffect):
            fx.setColor(QColor(0, 0, 0, alpha))


def vbox(parent: QWidget | None = None, margin: int | tuple = 0, spacing: int = 0) -> QVBoxLayout:
    lay = QVBoxLayout(parent)
    _box(lay, margin, spacing)
    return lay


def hbox(parent: QWidget | None = None, margin: int | tuple = 0, spacing: int = 0) -> QHBoxLayout:
    lay = QHBoxLayout(parent)
    _box(lay, margin, spacing)
    return lay


def _box(lay: QBoxLayout, margin, spacing) -> None:
    m = (margin,) * 4 if isinstance(margin, int) else margin
    lay.setContentsMargins(*m)
    lay.setSpacing(spacing)


def clear_layout(lay: QLayout) -> None:
    while lay.count():
        item = lay.takeAt(0)
        w = item.widget()
        if w is not None:
            w.setParent(None)
            w.deleteLater()
        elif item.layout():
            clear_layout(item.layout())


def passthrough(*widgets: QWidget) -> None:
    """Let clicks on labels inside a button reach the button."""
    for w in widgets:
        w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)


class FlowLayout(QLayout):
    """Lays children left to right and wraps to the next line, like words."""

    def __init__(self, parent: QWidget | None = None, spacing: int = 8) -> None:
        super().__init__(parent)
        self._items = []
        self._gap = spacing
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item) -> None:  # noqa: N802
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, i):  # noqa: N802
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):  # noqa: N802
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802
        return self._layout(QRect(0, 0, width, 0), False)

    def setGeometry(self, rect: QRect) -> None:  # noqa: N802
        super().setGeometry(rect)
        self._layout(rect, True)

    def sizeHint(self) -> QSize:  # noqa: N802
        return self.minimumSize()

    def minimumSize(self) -> QSize:  # noqa: N802
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        return size

    def _layout(self, rect: QRect, apply: bool) -> int:
        x, y, line = rect.x(), rect.y(), 0
        for item in self._items:
            hint = item.sizeHint()
            if x + hint.width() > rect.right() + 1 and line:
                x, y, line = rect.x(), y + line + self._gap, 0
            if apply:
                item.setGeometry(QRect(QPoint(x, y), hint))
            x += hint.width() + self._gap
            line = max(line, hint.height())
        return y + line - rect.y()


# ------------------------------------------------------------ painted bits


class Switch(QAbstractButton):
    """An on/off switch whose knob slides with a little bounce."""

    def __init__(self, name: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setAccessibleName(name)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(52, 30)
        self._pos = 0.0
        self._anim = QPropertyAnimation(self, b"pos", self)
        self._anim.setDuration(220)
        self._anim.setEasingCurve(QEasingCurve.Type.OutBack)
        self.toggled.connect(self._slide)

    def _slide(self, on: bool) -> None:
        if ANIMATE and self.isVisible():
            self._anim.stop()
            self._anim.setStartValue(self._pos)
            self._anim.setEndValue(1.0 if on else 0.0)
            self._anim.start()
        else:
            self._pos = 1.0 if on else 0.0
            self.update()

    def get_pos(self) -> float:
        return self._pos

    def set_pos(self, v: float) -> None:
        self._pos = v
        self.update()

    pos = Property(float, get_pos, set_pos)

    def paintEvent(self, _e) -> None:  # noqa: N802
        t = T()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(t.pri if self.isChecked() else t.line))
        p.drawRoundedRect(QRectF(0, 0, 52, 30), 15, 15)
        x = 3 + 22 * self._pos
        p.setBrush(QColor(0, 0, 0, 60))
        p.drawEllipse(QRectF(x, 5, 24, 24))
        p.setBrush(QColor("#ffffff"))
        p.drawEllipse(QRectF(x, 3, 24, 24))
        if self.hasFocus():
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(t.acc), 2))
            p.drawRoundedRect(QRectF(1, 1, 50, 28), 14, 14)


class OctLabel(QLabel):
    """A picture cut to the octagon shape."""

    def __init__(
        self, image: QImage | None = None, width: int = 80, aspect: float = art.OCT_ASPECT
    ) -> None:
        super().__init__()
        self._w, self._aspect = width, aspect
        self.setFixedSize(width, round(width / aspect))
        if image is not None:
            self.set_image(image)

    def set_image(self, image: QImage) -> None:
        self.setPixmap(art.oct_pixmap(image, self._w, self._aspect))


class Hero(QWidget):
    """The picture band on the Today screen. Its art changes with the theme."""

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumHeight(232)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        add_shadow(self)

    def paintEvent(self, _e) -> None:  # noqa: N802
        p = QPainter(self)
        art.paint_scene(p, QRectF(self.rect()), _themes.shown if _themes else "theatre")


class ProgressBar(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setFixedHeight(9)
        self._v = 0.0
        self._anim = QPropertyAnimation(self, b"value", self)
        self._anim.setDuration(500)
        self._anim.setEasingCurve(QEasingCurve.Type.OutBack)

    def set_fraction(self, v: float) -> None:
        if ANIMATE and self.isVisible():
            self._anim.stop()
            self._anim.setStartValue(self._v)
            self._anim.setEndValue(v)
            self._anim.start()
        else:
            self.set_value(v)

    def get_value(self) -> float:
        return self._v

    def set_value(self, v: float) -> None:
        self._v = v
        self.update()

    value = Property(float, get_value, set_value)

    def paintEvent(self, _e) -> None:  # noqa: N802
        t = T()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(t.line))
        p.drawRoundedRect(QRectF(self.rect()), 4.5, 4.5)
        if self._v > 0:
            clip = QPainterPath()
            clip.addRoundedRect(QRectF(self.rect()), 4.5, 4.5)
            p.setClipPath(clip)
            p.setBrush(QColor(t.pri))
            p.drawRoundedRect(QRectF(0, 0, self.width() * min(1.05, self._v), 9), 4.5, 4.5)


class OrganMap(QWidget):
    """The view map: an organ drawing with a numbered stop for every view.

    A stop fills in once a photo of that view is taken. The stop the next
    photo will be saved as is ringed in the accent colour.
    """

    picked = Signal(int)

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumSize(190, 270)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMouseTracking(True)
        self._proc: Procedure | None = None
        self._done: set[int] = set()
        self._cur = 0
        self._pulse = 1.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(380)
        self._anim.setEasingCurve(QEasingCurve.Type.OutBack)
        self._anim.setStartValue(0.6)
        self._anim.setEndValue(1.0)
        self._anim.valueChanged.connect(self._set_pulse)

    def _set_pulse(self, v) -> None:
        self._pulse = float(v)
        self.update()

    def set_state(self, proc: Procedure, done: set[int], current: int) -> None:
        moved = current != self._cur or proc is not self._proc
        self._proc, self._done, self._cur = proc, set(done), current
        if moved and ANIMATE and self.isVisible():
            self._anim.stop()
            self._anim.start()
        self.update()

    def _frame(self) -> QRectF:
        scale = min(self.width() / 260, self.height() / 380)
        w, h = 260 * scale, 380 * scale
        return QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)

    def _stop(self, k: int) -> QPointF:
        f = self._frame()
        s = self._proc.sites[k]
        return QPointF(f.x() + s.x / 260 * f.width(), f.y() + s.y / 380 * f.height())

    def site_at(self, pos: QPointF) -> int | None:
        if not self._proc:
            return None
        best, dist = None, 22.0
        for k in range(len(self._proc.sites)):
            d = (self._stop(k) - pos).manhattanLength()
            if d < dist:
                best, dist = k, d
        return best

    def mouseMoveEvent(self, e: QMouseEvent) -> None:  # noqa: N802
        k = self.site_at(e.position())
        self.setCursor(
            Qt.CursorShape.PointingHandCursor if k is not None else Qt.CursorShape.ArrowCursor
        )
        self.setToolTip(self._proc.sites[k].name if k is not None else "")

    def mousePressEvent(self, e: QMouseEvent) -> None:  # noqa: N802
        k = self.site_at(e.position())
        if k is not None:
            self.picked.emit(k)

    def paintEvent(self, _e) -> None:  # noqa: N802
        if not self._proc:
            return
        t = T()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        f = self._frame()
        p.drawPixmap(f, art.organ_pixmap(self._proc, t, 380, "map"), QRectF())
        font = QFont(self.font())
        font.setPixelSize(14)
        font.setBold(True)
        p.setFont(font)
        for k in range(len(self._proc.sites)):
            c = self._stop(k)
            done, cur = k in self._done, k == self._cur
            r = 13.5 * (1.28 * self._pulse if cur else 1.0)
            if cur:
                halo = QColor(t.acc)
                halo.setAlpha(90)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(halo)
                p.drawEllipse(c, r + 5, r + 5)
            p.setBrush(QColor(t.pri if done else t.panel))
            p.setPen(QPen(QColor(t.acc if cur else (t.pri if done else t.mut)), 2))
            p.drawEllipse(c, r, r)
            p.setPen(QColor(t.prii if done else t.ink))
            p.drawText(
                QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r), Qt.AlignmentFlag.AlignCenter, str(k + 1)
            )


class Ring(QWidget):
    """The big progress ring on the Hand over screen."""

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumSize(200, 200)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.percent = 0.0
        self.icon = "usb"
        self.finished = False

    def set(self, percent: float, icon: str, finished: bool) -> None:
        self.percent, self.icon, self.finished = percent, icon, finished
        self.update()

    def paintEvent(self, _e) -> None:  # noqa: N802
        t = T()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        side = min(self.width(), self.height(), 290)
        r = QRectF((self.width() - side) / 2, (self.height() - side) / 2, side, side).adjusted(
            14, 14, -14, -14
        )
        pen_w = side * 0.057
        p.setBrush(QColor(t.p2))
        p.setPen(QPen(QColor(t.line), pen_w))
        p.drawEllipse(r)
        if self.percent > 0:
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(t.pri), pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawArc(r, 90 * 16, -round(360 * 16 * min(100.0, self.percent) / 100))
        size = round(side * 0.42)
        name = "ok" if self.finished else self.icon
        pix = art.icon_pixmap(name, t.ok if self.finished else t.ink, size, 1.5)
        p.drawPixmap(QPointF(self.width() / 2 - size / 2, self.height() / 2 - size / 2), pix)


class Shutter(QAbstractButton):
    """The big round photo button."""

    def __init__(self) -> None:
        super().__init__()
        self.setFixedSize(92, 92)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName("Take photo")
        self.setToolTip("Take photo (space, or the foot pedal)")

    def paintEvent(self, _e) -> None:  # noqa: N802
        t = T()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c = QPointF(46, 46)
        p.setPen(QPen(QColor(t.acc if self.hasFocus() else t.pri), 3))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(c, 43.5, 43.5)
        r = 35 if self.isDown() else 37
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(t.pri) if self.isEnabled() else QColor(t.line))
        p.drawEllipse(c, r, r)
        p.drawPixmap(QPointF(30, 30), art.icon_pixmap("cam", t.prii, 32))


class Stage(QWidget):
    """The live picture. Always on black, whatever the theme."""

    double_clicked = Signal()

    def mouseDoubleClickEvent(self, _e) -> None:  # noqa: N802 (Qt name)
        self.double_clicked.emit()

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumHeight(300)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.frame: QImage | None = None
        self.patient = ("", "")
        self.source_text = ""
        self.frozen = False
        self.recording_text = ""
        self.message = ""
        self.octagon = True
        self._flash = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(260)
        self._anim.setStartValue(0.75)
        self._anim.setEndValue(0.0)
        self._anim.valueChanged.connect(self._set_flash)

    def _set_flash(self, v) -> None:
        self._flash = float(v)
        self.update()

    def flash(self) -> None:
        if ANIMATE:
            self._anim.stop()
            self._anim.start()

    def show_frame(self, frame: QImage) -> None:
        if not frame.isNull() and not self.frozen:
            self.frame = frame
            self.message = ""
            self.update()

    def picture_rect(self) -> QRectF:
        area = QRectF(self.rect()).adjusted(14, 14, -14, -14)
        if self.frame is None:
            return area
        size = QSize(self.frame.size()).scaled(
            area.size().toSize(), Qt.AspectRatioMode.KeepAspectRatio
        )
        return QRectF(
            area.center().x() - size.width() / 2,
            area.center().y() - size.height() / 2,
            size.width(),
            size.height(),
        )

    def paintEvent(self, _e) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHints(
            QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform
        )
        shape = QPainterPath()
        shape.addRoundedRect(QRectF(self.rect()), 22, 22)
        p.setClipPath(shape)
        p.fillRect(self.rect(), QColor(STAGE))
        font = QFont(self.font())
        if self.frame is not None:
            r = self.picture_rect()
            p.save()
            if self.octagon:  # only the drawn demo picture is cut to the scope shape
                p.setClipPath(art.oct_path(r), Qt.ClipOperation.IntersectClip)
            p.drawImage(r, self.frame)
            if self._flash > 0:
                p.fillRect(r, QColor(255, 255, 255, round(255 * self._flash)))
            p.restore()
        else:
            p.setPen(QColor("#b4bcbc"))
            font.setPixelSize(18)
            p.setFont(font)
            p.drawText(
                self.rect().adjusted(60, 40, -60, -40),
                Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                self.message or "No video signal",
            )
        font.setPixelSize(15)
        font.setBold(True)
        p.setFont(font)
        p.setPen(QColor("#e9ecec"))
        p.drawText(QPointF(20, 34), self.patient[0])
        font.setBold(False)
        p.setFont(font)
        p.setPen(QColor("#b4bcbc"))
        p.drawText(QPointF(20, 55), self.patient[1])
        font.setPixelSize(14)
        p.setFont(font)
        p.drawText(
            QRectF(20, self.height() - 58, 320, 44),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom,
            self.source_text,
        )
        if self.frozen:
            self._pill(p, "Frozen", QColor("#e9ecec"), QColor("#111111"), bottom=True)
        if self.recording_text:
            self._pill(p, self.recording_text, QColor(REC), QColor("#ffffff"), bottom=False)
            p.setClipping(False)
            p.setPen(QPen(QColor(REC), 4))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(QRectF(self.rect()).adjusted(2, 2, -2, -2), 21, 21)

    def _pill(self, p: QPainter, text: str, bg: QColor, fg: QColor, bottom: bool) -> None:
        font = QFont(self.font())
        font.setPixelSize(15)
        font.setBold(True)
        p.setFont(font)
        w = p.fontMetrics().horizontalAdvance(text) + 30
        r = QRectF(self.width() - w - 18, self.height() - 52 if bottom else 16, w, 34)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(bg)
        p.drawRoundedRect(r, 17, 17)
        p.setPen(fg)
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, text)


class MarkCanvas(QWidget):
    """The chosen picture, large. A click places an arrow or a circle on it."""

    clicked_at = Signal(float, float)

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumSize(240, 220)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.image: QImage | None = None
        self.marks: list = []
        self.bright = False
        self.whole = False  # X-ray pictures: shown whole on black, nothing cut off

    def heightForWidth(self, w: int) -> int:  # noqa: N802
        return round(min(w - 20, 420) / 1.2) + 20

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return True

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(440, 370)

    def picture_rect(self) -> QRectF:
        w = min(self.width() - 20, 420, (self.height() - 20) * 1.2)
        h = w / 1.2
        return QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)

    def mousePressEvent(self, e: QMouseEvent) -> None:  # noqa: N802
        r = self.picture_rect()
        if self.image is not None and r.contains(e.position()):
            self.clicked_at.emit(
                (e.position().x() - r.x()) / r.width() * 120,
                (e.position().y() - r.y()) / r.height() * 100,
            )

    def paintEvent(self, _e) -> None:  # noqa: N802
        from catchscope.report import paint_marks

        p = QPainter(self)
        p.setRenderHints(
            QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform
        )
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(STAGE))
        p.drawRoundedRect(QRectF(self.rect()), 16, 16)
        if self.image is None:
            return
        r = self.picture_rect()
        p.save()
        if self.whole:
            from catchscope.report import whole_rect

            p.setClipRect(r)
            p.fillRect(r, QColor("#000000"))
            p.drawImage(whole_rect(self.image, r), self.image)
        else:
            p.setClipPath(art.oct_path(r))
            p.drawImage(r, art.crop_to_aspect(self.image))
        if self.bright:
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
            p.fillRect(r, QColor(60, 60, 60))
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        paint_marks(p, r, self.marks)
        p.restore()


class ThemeCard(QAbstractButton):
    """A small preview of a theme, with its scene, to pick it."""

    def __init__(self, key: str, compact: bool = False) -> None:
        super().__init__()
        self.key, self.compact = key, compact
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(f"{THEMES[key].name} theme")
        self.setMinimumSize(92 if compact else 176, 86 if compact else 176)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(96, 86) if self.compact else QSize(200, 178)

    def paintEvent(self, _e) -> None:  # noqa: N802
        t, me = T(), THEMES[self.key]
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        box = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.setBrush(QColor(t.soft if self.isChecked() else t.p2))
        on = self.isChecked() or self.hasFocus()
        p.setPen(
            QPen(
                QColor(t.pri if self.isChecked() else (t.acc if self.hasFocus() else t.line)),
                2 if on else 2,
            )
        )
        p.drawRoundedRect(box, 16, 16)
        pad = 7 if self.compact else 10
        text_h = 24 if self.compact else 52
        prev = QRectF(pad, pad, self.width() - 2 * pad, self.height() - 2 * pad - text_h)
        clip = QPainterPath()
        clip.addRoundedRect(prev, 9, 9)
        p.save()
        p.setClipPath(clip)
        p.fillRect(prev, QColor(me.bg))
        rail_w = prev.width() * 0.11
        p.fillRect(QRectF(prev.x(), prev.y(), rail_w, prev.height()), QColor(me.rail))
        inner = QRectF(
            prev.x() + rail_w + 6, prev.y() + 6, prev.width() - rail_w - 12, prev.height() - 12
        )
        p.setPen(Qt.PenStyle.NoPen)
        if self.compact:
            p.setBrush(QColor(me.panel))
            p.drawRoundedRect(inner, 5, 5)
            r = inner.height() * 0.26
            p.setBrush(QColor(me.pri))
            p.drawEllipse(QPointF(inner.x() + inner.width() * 0.32, inner.center().y()), r, r)
            p.setBrush(QColor(me.acc))
            p.drawEllipse(QPointF(inner.x() + inner.width() * 0.68, inner.center().y()), r, r)
        else:
            top = QRectF(inner.x(), inner.y(), inner.width(), inner.height() * 0.5)
            art.paint_scene(p, top, self.key, 6)
            p.setClipPath(clip)
            y = top.bottom() + 6
            h = inner.bottom() - y
            a = QRectF(inner.x(), y, inner.width() * 0.64, h)
            b = QRectF(a.right() + 6, y, inner.right() - a.right() - 6, h)
            p.setBrush(QColor(me.panel))
            p.drawRoundedRect(a, 6, 6)
            p.drawRoundedRect(b, 6, 6)
            p.setBrush(QColor(me.ink))
            p.drawRoundedRect(QRectF(a.x() + 8, a.y() + 8, a.width() * 0.5, 6), 3, 3)
            p.setBrush(QColor(me.pri))
            p.drawRoundedRect(QRectF(a.x() + 8, a.bottom() - 19, a.width() * 0.36, 12), 6, 6)
            p.setBrush(QColor(me.acc))
            r = min(b.width(), b.height()) * 0.3
            p.drawEllipse(b.center(), r, r)
        p.restore()
        font = QFont(self.font())
        font.setPixelSize(14 if self.compact else 18)
        font.setWeight(QFont.Weight.DemiBold if self.compact else QFont.Weight.Bold)
        p.setFont(font)
        p.setPen(QColor(t.ink))
        if self.compact:
            p.drawText(
                QRectF(0, self.height() - text_h - 4, self.width(), text_h),
                Qt.AlignmentFlag.AlignCenter,
                me.name,
            )
        else:
            p.drawText(
                QRectF(pad + 4, self.height() - text_h - 4, self.width(), 26),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                me.name,
            )
            font.setPixelSize(15)
            font.setWeight(QFont.Weight.Normal)
            p.setFont(font)
            p.setPen(QColor(t.mut))
            p.drawText(
                QRectF(pad + 4, self.height() - text_h + 20, self.width() - 2 * pad, 22),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                me.blurb,
            )
