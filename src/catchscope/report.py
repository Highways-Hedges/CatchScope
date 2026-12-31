"""The printed report: built once, shown as the preview and saved as a PDF."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from html import escape
from pathlib import Path

from PySide6.QtCore import QMarginsF, QPointF, QRectF, QSizeF, Qt, QUrl
from PySide6.QtGui import (
    QColor,
    QImage,
    QPageLayout,
    QPageSize,
    QPainter,
    QPainterPath,
    QPdfWriter,
    QPen,
    QTextDocument,
    QTextDocumentWriter,
)

from catchscope.art import crop_to_aspect, oct_path
from catchscope.model import Case, Mark, Shot, data_dir
from catchscope.theme import settings

MAX_PICTURES = 8


def mark_path(mark: Mark) -> QPainterPath:
    """The shape of a mark in the 120 x 100 space used for placing it."""
    path = QPainterPath()
    if mark.kind == "circle":
        path.addEllipse(QPointF(mark.x, mark.y), 11, 11)
    else:
        path.moveTo(mark.x + 20, mark.y - 16)
        path.lineTo(mark.x, mark.y)
        path.moveTo(mark.x + 9, mark.y - 1.5)
        path.lineTo(mark.x, mark.y)
        path.lineTo(mark.x + 3, mark.y - 9)
    return path


def paint_marks(painter: QPainter, rect: QRectF, marks: list[Mark]) -> None:
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.translate(rect.topLeft())
    painter.scale(rect.width() / 120, rect.height() / 100)
    for mark in marks:
        path = mark_path(mark)
        for colour, width in ((QColor(0, 0, 0, 140), 3.4), (QColor("#ffe14d"), 1.8)):
            painter.setPen(
                QPen(
                    colour,
                    width,
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap,
                    Qt.PenJoinStyle.RoundJoin,
                )
            )
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(path)
    painter.restore()


def whole_rect(image: QImage, box: QRectF) -> QRectF:
    """Where the whole of a picture sits inside a box, keeping its shape."""
    if image.isNull() or image.height() == 0:
        return box
    scale = min(box.width() / image.width(), box.height() / image.height())
    w, h = image.width() * scale, image.height() * scale
    return QRectF(box.x() + (box.width() - w) / 2, box.y() + (box.height() - h) / 2, w, h)


def marked_image(shot: Shot, width: int = 480, octagon: bool = True, whole: bool = False) -> QImage:
    """A copy of the picture with its marks drawn on. The original is untouched.

    ``whole`` is for X-ray pictures: nothing is cut off. The picture is fitted
    onto black and keeps every edge and corner.
    """
    out = QImage(width, round(width / 1.2), QImage.Format.Format_ARGB32)
    out.fill(Qt.GlobalColor.black if whole else Qt.GlobalColor.white)
    painter = QPainter(out)
    painter.setRenderHints(
        QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform
    )
    rect = QRectF(0, 0, out.width(), out.height())
    if whole:
        painter.drawImage(whole_rect(shot.image, rect), shot.image)
    else:
        if octagon:
            painter.setClipPath(oct_path(rect))
        painter.drawImage(rect, crop_to_aspect(shot.image))
    paint_marks(painter, rect, shot.marks)
    painter.end()
    return out


PDF_DOTS_PER_INCH = 96
PICTURE_SIZES = {2: (236, 197), 3: (158, 132), 4: (118, 98)}


@dataclass
class ReportSetup:
    """How every report looks: the heading, and which parts are printed."""

    hospital: str = "Your hospital name"
    address: str = "Address and phone, from Settings"
    footer: str = ""
    per_row: int = 4
    show_pictures: bool = True
    show_reason: bool = True

    def __post_init__(self) -> None:
        if self.per_row not in PICTURE_SIZES:
            self.per_row = 4

    @classmethod
    def from_dict(cls, d: object) -> ReportSetup:
        base = cls()
        if not isinstance(d, dict):
            return base
        try:
            return cls(
                hospital=str(d.get("hospital", base.hospital))[:120],
                address=str(d.get("address", base.address))[:240],
                footer=str(d.get("footer", base.footer))[:240],
                per_row=int(d.get("per_row", base.per_row)),
                show_pictures=bool(d.get("show_pictures", base.show_pictures)),
                show_reason=bool(d.get("show_reason", base.show_reason)),
            )
        except (TypeError, ValueError):
            return base


def load_setup() -> ReportSetup:
    try:
        return ReportSetup.from_dict(
            json.loads(str(settings().value("report/setup", "") or "null"))
        )
    except ValueError:
        return ReportSetup()


def save_setup(setup: ReportSetup) -> None:
    settings().setValue("report/setup", json.dumps(asdict(setup)))


def logo_path() -> Path:
    return data_dir() / "report-logo.png"


def load_logo() -> QImage | None:
    image = QImage(str(logo_path())) if logo_path().exists() else QImage()
    return None if image.isNull() else image


def set_logo(source: Path) -> None:
    """Keep a copy of the hospital's logo for the report heading."""
    image = QImage(str(source))
    if image.isNull():
        raise ValueError("That file is not a picture CatchScope can read")
    if max(image.width(), image.height()) > 600:
        image = image.scaled(
            600,
            600,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
    logo_path().parent.mkdir(parents=True, exist_ok=True)
    if not image.save(str(logo_path()), "PNG"):
        raise OSError("The logo could not be saved")


def clear_logo() -> None:
    logo_path().unlink(missing_ok=True)


def report_html(case: Case, setup: ReportSetup | None = None, logo: QImage | None = None) -> str:
    e = escape
    setup = setup or load_setup()
    chosen = case.starred()[:MAX_PICTURES] if setup.show_pictures else []
    n = setup.per_row
    width, height = PICTURE_SIZES[n]
    cells = ""
    for i, shot in enumerate(chosen):
        if i % n == 0:
            cells += "<tr>" if i == 0 else "</tr><tr>"
        cells += (
            f'<td width="{100 // n}%" align="center" style="padding:4px">'
            f'<img src="shot:{shot.id}" width="{width}" height="{height}">'
            f'<br><span style="font-size:9pt">{e(shot.caption)}</span></td>'
        )
    pictures = f'<table width="100%" cellspacing="0">{cells}</tr></table>' if chosen else ""
    lines = "".join(
        f'<p style="margin:0 0 6px 0"><b>{e(g)}.</b> {e(t)}</p>' for g, t in case.report_lines()
    )
    extra = case.detail_lines()
    details = (
        '<table width="100%" cellspacing="0" cellpadding="2" style="margin:0 0 8px 0">'
        + "".join(
            f'<tr><td width="34%"><b>{e(caption)}:</b></td><td>{e(text)}</td></tr>'
            for caption, text in extra
        )
        + "</table>"
        if extra
        else ""
    )
    conclusion = (
        (
            f'<table width="100%" cellpadding="8" style="margin-top:8px"><tr><td bgcolor="#eef1f5">'
            f"<b>Conclusion.</b> {e(case.conclusion)}</td></tr></table>"
        )
        if case.conclusion.strip()
        else ""
    )
    if case.signed and case.signed_at:
        sign = (
            f'<table align="right" cellpadding="8" style="margin-top:22px" border="1" '
            f'bordercolor="#1d6b4a"><tr><td align="center" style="color:#1d6b4a">'
            f'<span style="font-size:14pt;font-weight:800">Signed</span><br>'
            f"{e(case.consultant or 'Consultant')}, {case.signed_at:%d %b %Y}</td></tr></table>"
        )
    else:
        sign = '<p align="right" style="color:#556070;margin-top:26px">Draft, not signed yet</p>'
    mark = ""
    if logo is not None:
        shown_h = 54
        shown_w = max(1, round(logo.width() * shown_h / max(1, logo.height())))
        mark = (
            f'<td width="{shown_w + 12}" valign="middle">'
            f'<img src="logo:hospital" width="{shown_w}" height="{shown_h}"></td>'
        )
    reason = (
        f'<tr><td colspan="2"><b>Reason:</b> {e(case.reason or "Not recorded")}</td></tr>'
        if setup.show_reason
        else ""
    )
    footer = (
        f'<br clear="all"><hr><p style="color:#556070;font-size:9pt">{e(setup.footer)}</p>'
        if setup.footer.strip()
        else ""
    )
    return f"""<html><body style="font-size:10.5pt;color:#1b2430">
<table width="100%"><tr>{mark}<td valign="middle">
<span style="font-size:16pt;font-weight:800">{e(setup.hospital)}</span><br>
<span style="color:#556070">{e(setup.address)}</span></td></tr></table><hr>
<p style="font-size:15pt;font-weight:700;margin:12px 0 8px 0">{e(case.procedure.name)} report</p>
<table width="100%" cellspacing="0" cellpadding="2">
<tr><td width="50%"><b>Name:</b> {e(case.name)}</td><td><b>Number:</b> {e(case.number)}</td></tr>
<tr><td><b>Age, sex:</b> {e(case.age_sex)}</td><td><b>Consultant:</b> {e(case.consultant)}</td></tr>
{reason}</table>
{pictures}{details}{lines}{conclusion}{sign}{footer}</body></html>"""


def build_document(case: Case) -> QTextDocument:
    doc = QTextDocument()
    setup = load_setup()
    width = PICTURE_SIZES[setup.per_row][0]
    for shot in case.starred()[:MAX_PICTURES]:
        doc.addResource(
            QTextDocument.ResourceType.ImageResource,
            QUrl(f"shot:{shot.id}"),
            marked_image(shot, max(480, width * 3), whole=case.procedure.xray),
        )
    logo = load_logo()
    if logo is not None:
        doc.addResource(QTextDocument.ResourceType.ImageResource, QUrl("logo:hospital"), logo)
    doc.setDefaultStyleSheet("p{margin:0}")
    doc.setHtml(report_html(case, setup, logo))
    return doc


def write_for_word(case: Case, path: Path) -> Path:
    """Save the report as an OpenDocument file, which Word and LibreOffice open and edit."""
    path.parent.mkdir(parents=True, exist_ok=True)
    writer = QTextDocumentWriter(str(path), b"ODF")
    if not writer.write(build_document(case)):
        raise OSError(f"The report could not be written to {path}")
    return path


def write_pdf(case: Case, path: Path) -> Path:
    """Save the report as an A4 PDF. A draft is marked as a draft on the page."""
    path.parent.mkdir(parents=True, exist_ok=True)
    writer = QPdfWriter(str(path))
    # The report is laid out in screen points, so the page is measured the same way.
    # Without this the words come out a twelfth of their size.
    writer.setResolution(PDF_DOTS_PER_INCH)
    writer.setPageLayout(
        QPageLayout(
            QPageSize(QPageSize.PageSizeId.A4),
            QPageLayout.Orientation.Portrait,
            QMarginsF(16, 16, 16, 16),
            QPageLayout.Unit.Millimeter,
        )
    )
    writer.setTitle(f"{case.procedure.name} report, {case.number}")
    writer.setCreator("CatchScope")
    doc = build_document(case)
    doc.setPageSize(QSizeF(writer.pageLayout().paintRectPixels(writer.resolution()).size()))
    doc.print_(writer)
    if not path.exists() or path.stat().st_size == 0:
        raise OSError(f"The report could not be saved to {path}")
    return path
