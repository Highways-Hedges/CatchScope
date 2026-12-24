"""Two visits of the same patient, side by side."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QDialog, QPushButton, QScrollArea, QWidget

from catchscope.model import Case, Shot
from catchscope.ui import widgets as W
from catchscope.ui.widgets import button, hbox, label, panel, vbox


def visit_title(case: Case) -> str:
    return f"{case.day:%d %b %Y}, {case.procedure.name}"


class Side(QWidget):
    """One visit: a large picture, the pictures to choose from, and what was written."""

    def __init__(self, heading: QWidget) -> None:
        super().__init__()
        lay = vbox(self, 0, 10)
        lay.addWidget(heading)
        self.big = W.MarkCanvas()
        self.big.setMinimumHeight(300)
        self.big.setCursor(Qt.CursorShape.ArrowCursor)
        lay.addWidget(self.big, 1)
        self.caption = label("", "strong", wrap=True)
        lay.addWidget(self.caption)
        self.strip_host = QWidget()
        self.strip = hbox(self.strip_host, 0, 8)
        area = QScrollArea()
        area.setWidget(self.strip_host)
        area.setWidgetResizable(True)
        area.setFrameShape(QScrollArea.Shape.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area.setFixedHeight(96)
        area.setStyleSheet("QScrollBar:horizontal{height:8px;}")
        lay.addWidget(area)
        self.words = label("", wrap=True)
        self.words.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        box = panel("inset", shadow=False)
        vbox(box, 14).addWidget(self.words)
        box.setMinimumHeight(110)
        lay.addWidget(box)
        self.case: Case | None = None
        self.shot: Shot | None = None
        self.thumbs: list[QPushButton] = []

    def show_case(self, case: Case) -> None:
        self.case = case
        W.clear_layout(self.strip)
        self.thumbs = []
        for shot in case.shots:
            b = QPushButton()
            b.setProperty("kind", "plain")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFixedSize(92, 78)
            b.setAccessibleName(shot.name)
            b.setToolTip(shot.caption)
            pic = W.OctLabel(shot.image, 84)
            vbox(b, 4).addWidget(pic)
            W.passthrough(pic)
            b.clicked.connect(lambda _=False, s=shot: self.show_shot(s))
            self.strip.addWidget(b)
            self.thumbs.append(b)
        self.strip.addStretch(1)
        lines = [f"{g}: {t}" for g, t in case.report_lines()]
        if case.conclusion.strip():
            lines.append(f"Conclusion: {case.conclusion.strip()}")
        state = "Signed" if case.signed else "Not signed"
        self.words.setText("\n".join(lines) or f"Nothing was written for this visit. {state}.")
        first = next((s for s in case.shots if s.star), case.shots[0] if case.shots else None)
        self.show_shot(first)

    def show_shot(self, shot: Shot | None) -> None:
        self.shot = shot
        self.big.image = shot.image if shot else None
        self.big.marks = shot.marks if shot else []
        self.big.update()
        self.caption.setText(shot.caption if shot else "No pictures were kept for this visit.")


class Comparison(QDialog):
    def __init__(self, case: Case, others: list[Case], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Compare visits, {case.name}")
        self.setObjectName("root")
        self.resize(1280, 820)
        self.others = others
        lay = vbox(self, 20, 14)
        top = hbox(spacing=12)
        top.addWidget(label(f"{case.name}, {case.number}", "h1", size=24, weight=700), 1)
        top.addWidget(button("Close", "b", on_click=self.close))
        lay.addLayout(top)

        self.choice = QComboBox()
        self.choice.setAccessibleName("Earlier visit")
        for other in others:
            self.choice.addItem(visit_title(other))
        self.choice.currentIndexChanged.connect(self._choose)
        this_head = label(f"This visit: {visit_title(case)}", "h2")
        self.left = Side(this_head)
        self.right = Side(self.choice)
        row = hbox(spacing=20)
        row.addWidget(self.left, 1)
        row.addWidget(self.right, 1)
        lay.addLayout(row, 1)
        self.left.show_case(case)
        self._choose(0)

    def _choose(self, index: int) -> None:
        if 0 <= index < len(self.others):
            self.right.show_case(self.others[index])
