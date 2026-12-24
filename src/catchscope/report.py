"""The printed report: built once, shown as the preview and saved as a PDF."""

from __future__ import annotations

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
from catchscope.model import Case, Mark, Shot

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


def marked_image(shot: Shot, width: int = 480, octagon: bool = True) -> QImage:
    """A copy of the picture with its marks drawn on. The original is untouched."""
    src = crop_to_aspect(shot.image)
    out = QImage(width, round(width / 1.2), QImage.Format.Format_ARGB32)
    out.fill(Qt.GlobalColor.white)
    painter = QPainter(out)
    painter.setRenderHints(
        QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform
    )
    rect = QRectF(0, 0, out.width(), out.height())
    if octagon:
        painter.setClipPath(oct_path(rect))
    painter.drawImage(rect, src)
    paint_marks(painter, rect, shot.marks)
    painter.end()
    return out


def report_html(
    case: Case,
    hospital: str = "Your hospital name",
    address: str = "Address and phone, from Settings",
) -> str:
    e = escape
    chosen = case.starred()[:MAX_PICTURES]
    cells = ""
    for i, shot in enumerate(chosen):
        if i % 4 == 0:
            cells += "<tr>" if i == 0 else "</tr><tr>"
        cells += (
            f'<td width="25%" align="center" style="padding:4px"><img src="shot:{shot.id}" width="118" height="98">'
            f'<br><span style="font-size:9pt">{e(shot.caption)}</span></td>'
        )
    pictures = f'<table width="100%" cellspacing="0">{cells}</tr></table>' if chosen else ""
    lines = "".join(
        f'<p style="margin:0 0 6px 0"><b>{e(g)}.</b> {e(t)}</p>' for g, t in case.report_lines()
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
    return f"""<html><body style="font-size:10.5pt;color:#1b2430">
<table width="100%"><tr><td><span style="font-size:16pt;font-weight:800">{e(hospital)}</span><br>
<span style="color:#556070">{e(address)}</span></td></tr></table><hr>
<p style="font-size:15pt;font-weight:700;margin:12px 0 8px 0">{e(case.procedure.name)} report</p>
<table width="100%" cellspacing="0" cellpadding="2">
<tr><td width="50%"><b>Name:</b> {e(case.name)}</td><td><b>Number:</b> {e(case.number)}</td></tr>
<tr><td><b>Age, sex:</b> {e(case.age_sex)}</td><td><b>Consultant:</b> {e(case.consultant)}</td></tr>
<tr><td colspan="2"><b>Reason:</b> {e(case.reason or "Not recorded")}</td></tr></table>
{pictures}{lines}{conclusion}{sign}</body></html>"""


def build_document(case: Case) -> QTextDocument:
    doc = QTextDocument()
    for shot in case.starred()[:MAX_PICTURES]:
        doc.addResource(
            QTextDocument.ResourceType.ImageResource, QUrl(f"shot:{shot.id}"), marked_image(shot)
        )
    doc.setDefaultStyleSheet("p{margin:0}")
    doc.setHtml(report_html(case))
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
