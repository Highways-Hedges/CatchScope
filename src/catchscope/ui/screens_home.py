"""Today, Library and Settings: the screens outside a case."""

from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QButtonGroup,
    QFileDialog,
    QGridLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QWidget,
)

from catchscope import report
from catchscope.capture import system_camera
from catchscope.model import DONE, REPORT_DUE, WAITING, Case, data_dir
from catchscope.theme import THEMES
from catchscope.ui import widgets as W
from catchscope.ui.widgets import T, button, hbox, label, panel, vbox

_NUMBER_WORDS = (
    "No one is",
    "One person is",
    "Two people are",
    "Three people are",
    "Four people are",
    "Five people are",
    "Six people are",
)


def greeting(now: datetime | None = None) -> str:
    hour = (now or datetime.now()).hour
    return "Good morning" if hour < 12 else "Good afternoon" if hour < 17 else "Good evening"


def waiting_line(n: int) -> str:
    who = _NUMBER_WORDS[n] if n < len(_NUMBER_WORDS) else f"{n} people are"
    return f"{who} still waiting today."


def scroll(inner: QWidget) -> QScrollArea:
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    area.setWidget(inner)
    return area


class Screen(QWidget):
    def __init__(self, ctx) -> None:
        super().__init__()
        self.ctx = ctx

    @property
    def state(self):
        return self.ctx.state

    def refresh(self) -> None: ...

    def enter(self) -> None: ...

    def leave(self) -> None: ...


class TodayScreen(Screen):
    def __init__(self, ctx) -> None:
        super().__init__(ctx)
        self.filter = "All"
        root = vbox(self, 0, 18)

        self.hero = W.Hero()
        hl = vbox(self.hero, (34, 28, 34, 26), 6)
        self.hello = label("", size=40, weight=700)
        self.sub = label("", size=19)
        hl.addWidget(self.hello)
        hl.addWidget(self.sub)
        hl.addStretch(1)
        self.next_card = panel("card")
        nl = hbox(self.next_card, (20, 14, 14, 14), 22)
        col = vbox(spacing=0)
        self.next_when, self.next_name, self.next_meta = (
            label("", "mut"),
            label("", size=21, weight=700),
            label("", "mut"),
        )
        for w in (self.next_when, self.next_name, self.next_meta):
            col.addWidget(w)
        nl.addLayout(col)
        self.start = button(
            "Start this case", "p", "next", self._start_next, icon_after=True, min_height=56
        )
        nl.addWidget(self.start)
        row = hbox()
        row.addWidget(self.next_card)
        row.addStretch(1)
        hl.addLayout(row)
        root.addWidget(self.hero)

        body = hbox(spacing=18)
        root.addLayout(body, 1)

        lst = panel()
        ll = vbox(lst, (20, 18, 20, 10), 10)
        head = hbox(spacing=10)
        head.addWidget(label("Today’s list", "h2"))
        head.addStretch(1)
        self.filters = QButtonGroup(self)
        for name in ("All", "Waiting", "Done"):
            chip = button(name, "chip", checkable=True)
            chip.setChecked(name == "All")
            chip.clicked.connect(lambda _=False, n=name: self._set_filter(n))
            self.filters.addButton(chip)
            head.addWidget(chip)
        head.addWidget(button("Add patient", "b", "plus", self._add))
        ll.addLayout(head)
        self.rows_host = QWidget()
        self.rows = vbox(self.rows_host)
        ll.addWidget(scroll(self.rows_host), 1)
        ll.addWidget(
            label(
                "The six patients here at the start are samples. Patients you add are saved on "
                "this computer and stay on this list for the day. Older ones are in the Library.",
                "mut",
                wrap=True,
            )
        )
        body.addWidget(lst, 1)

        side = vbox(spacing=18)
        todo = panel()
        tl = vbox(todo, (20, 18, 20, 12), 4)
        tl.addWidget(label("Reports to finish", "h2"))
        self.todo = vbox()
        tl.addLayout(self.todo)
        side.addWidget(todo)
        room = panel()
        rl = vbox(room, (20, 18, 20, 14), 6)
        rl.addWidget(label("Room check", "h2"))
        self.checks = vbox(spacing=4)
        rl.addLayout(self.checks)
        rl.addStretch(1)
        side.addWidget(room, 1)
        holder = QWidget()
        holder.setLayout(side)
        holder.setFixedWidth(330)
        body.addWidget(holder)

    def _set_filter(self, name: str) -> None:
        self.filter = name
        self.refresh()

    def _add(self) -> None:
        self.state.new_patient()
        self.ctx.go("patient")

    def _start_next(self) -> None:
        waiting = self.state.waiting()
        if waiting:
            self._open(waiting[0])

    def _open(self, case: Case) -> None:
        self.state.open_case(case)
        self.ctx.go("patient" if case.status == WAITING else "report")

    def shown_cases(self) -> list[Case]:
        if self.filter == "Waiting":
            return [c for c in self.state.today() if c.status == WAITING]
        if self.filter == "Done":
            return [c for c in self.state.today() if c.status != WAITING]
        return self.state.today()

    def refresh(self) -> None:
        t = T()
        for w in (self.hello, self.sub):
            w.setStyleSheet(
                f"color:{t.ink};font-size:{40 if w is self.hello else 19}px;"
                f"font-weight:{700 if w is self.hello else 400};"
            )
        waiting = self.state.waiting()
        self.hello.setText(greeting())
        self.sub.setText(waiting_line(len(waiting)))
        self.next_card.setVisible(bool(waiting))
        if waiting:
            nxt = waiting[0]
            self.next_when.setText(f"Next, at {nxt.when}" if nxt.when else "Next")
            self.next_name.setText(nxt.name or "New patient")
            self.next_meta.setText(
                ", ".join(x for x in (nxt.age_sex, nxt.procedure.name.lower()) if x)
            )

        W.clear_layout(self.rows)
        for case in self.shown_cases():
            self.rows.addWidget(self._row(case))
        self.rows.addStretch(1)

        W.clear_layout(self.todo)
        due = [c for c in self.state.cases if c.status == REPORT_DUE][:3]
        for case in due:
            self.todo.addWidget(self._todo(case))
        if not due:
            self.todo.addWidget(label("Nothing waiting. Every report is signed.", "mut", wrap=True))

        W.clear_layout(self.checks)
        info = self.ctx.source.info()
        free = _free_gb()
        for icon, title, detail in (
            ("cam", "Camera signal", info.label()),
            ("pedal", "Foot pedal", "Works as the space key"),
            (
                "disk",
                "Storage",
                f"Room for about {int(free / 0.15):,} cases" if free else "Could not be checked",
            ),
        ):
            self.checks.addWidget(self._check(icon, title, detail))

    def _row(self, case: Case) -> QPushButton:
        b = QPushButton()
        b.setProperty("kind", "row")
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setMinimumHeight(64)
        b.setAccessibleName(f"{case.name or 'New patient'}, {case.procedure.name}, {case.status}")
        lay = hbox(b, (4, 8, 4, 8), 12)
        when = label(case.when, "strong")
        when.setFixedWidth(78)
        who = QWidget()
        wl = vbox(who)
        wl.addWidget(label(case.name or "New patient", "strong"))
        wl.addWidget(label(", ".join(x for x in (case.age_sex, case.number) if x), "mut"))
        proc = label(case.procedure.name)
        doc = label(case.consultant, "mut")
        pill = label(
            case.status,
            {WAITING: "pill-wait", REPORT_DUE: "pill-due", DONE: "pill-done"}[case.status],
        )
        pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(when)
        lay.addWidget(who, 14)
        lay.addWidget(proc, 11)
        lay.addWidget(doc, 10)
        lay.addWidget(pill)
        W.passthrough(when, who, proc, doc, pill)
        b.clicked.connect(lambda _=False, c=case: self._open(c))
        return b

    def _todo(self, case: Case) -> QPushButton:
        b = QPushButton()
        b.setProperty("kind", "plain")
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setMinimumHeight(66)
        b.setAccessibleName(f"Finish the report for {case.name}")
        lay = hbox(b, (2, 6, 2, 6), 12)
        thumb = (
            W.OctLabel(case.shots[min(7, len(case.shots) - 1)].image, 60)
            if case.shots
            else label("")
        )
        col = QWidget()
        cl = vbox(col)
        cl.addWidget(label(case.name, "strong"))
        cl.addWidget(label(f"{case.procedure.name}, {len(case.shots)} pictures", "mut"))
        arrow = label("")
        arrow.setPixmap(W.art.icon_pixmap("next", T().ink))
        lay.addWidget(thumb)
        lay.addWidget(col, 1)
        lay.addWidget(arrow)
        W.passthrough(thumb, col, arrow)
        b.clicked.connect(lambda _=False, c=case: self._open(c))
        return b

    def _check(self, icon: str, title: str, detail: str) -> QWidget:
        t = T()
        row = QWidget()
        lay = hbox(row, (0, 4, 0, 4), 12)
        badge = label("")
        badge.setFixedSize(38, 38)
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setPixmap(W.art.icon_pixmap(icon, t.ink))
        badge.setStyleSheet(f"background:{t.soft};border-radius:12px;")
        col = vbox()
        col.addWidget(label(title, "strong"))
        col.addWidget(label(detail, "mut", wrap=True))
        tick = label("")
        tick.setPixmap(W.art.icon_pixmap("ok", t.ok, 22, 2.6))
        tick.setAccessibleName("Ready")
        lay.addWidget(badge)
        lay.addLayout(col, 1)
        lay.addWidget(tick)
        return row


def _free_gb() -> float:
    try:
        path = data_dir()
        while not path.exists():
            path = path.parent
        return shutil.disk_usage(path).free / 1e9
    except OSError:
        return 0.0


class LibraryScreen(Screen):
    def __init__(self, ctx) -> None:
        super().__init__(ctx)
        root = vbox(self, 0, 18)
        head = hbox(spacing=12)
        head.addWidget(label("Library", "h1", size=32, weight=700))
        head.addStretch(1)
        self.search = QLineEdit()
        self.search.setProperty("flat", "panel")
        self.search.setPlaceholderText("Name, number or procedure")
        self.search.setAccessibleName("Search the library")
        self.search.setClearButtonEnabled(True)
        self.search.setFixedWidth(380)
        self.search.textChanged.connect(self.refresh)
        head.addWidget(self.search)
        root.addLayout(head)
        self.host = QWidget()
        self.flow = W.FlowLayout(self.host, 18)
        root.addWidget(scroll(self.host), 1)

    def matches(self) -> list[Case]:
        q = self.search.text().strip().lower()
        cases = [c for c in self.state.cases if c.shots]
        return [c for c in cases if q in f"{c.name} {c.number} {c.procedure.name}".lower()]

    def refresh(self) -> None:
        W.clear_layout(self.flow)
        found = self.matches()
        for case in found:
            self.flow.addWidget(self._card(case))
        if not found:
            self.flow.addWidget(
                label(
                    "Nothing matches. Try part of the name or the hospital number."
                    if self.search.text().strip()
                    else "No cases with pictures yet. They appear here once photos are taken.",
                    size=18,
                )
            )

    def _card(self, case: Case) -> QPushButton:
        b = QPushButton()
        b.setProperty("kind", "card")
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setFixedSize(300, 262)
        b.setAccessibleName(f"{case.name}, {case.procedure.name}")
        lay = vbox(b, 14, 10)
        collage = QWidget()
        collage.setStyleSheet("background:#08090a;border-radius:14px;")
        cl = hbox(collage, 8, 6)
        shots = case.shots
        pick = [
            shots[min(4, len(shots) - 1)],
            shots[min(1, len(shots) - 1)],
            shots[min(2, len(shots) - 1)],
        ]
        cl.addWidget(W.OctLabel(pick[0].image, 158))
        small = vbox(spacing=6)
        small.addWidget(W.OctLabel(pick[1].image, 84, 1.34))
        small.addWidget(W.OctLabel(pick[2].image, 84, 1.34))
        cl.addLayout(small)
        lay.addWidget(collage)
        name = label(case.name, size=18, weight=700)
        videos = f", {len(case.clips)} video{'s' * (len(case.clips) != 1)}" if case.clips else ""
        meta = label(f"{case.procedure.name}, {case.day:%d %b}{videos}", "mut")
        num = label(case.number)
        for w in (name, meta, num):
            lay.addWidget(w)
        W.passthrough(collage, name, meta, num)
        b.clicked.connect(lambda _=False, c=case: self._open(c))
        return b

    def _open(self, case: Case) -> None:
        self.state.open_case(case)
        self.ctx.go("report")


class SettingsScreen(Screen):
    def __init__(self, ctx) -> None:
        super().__init__(ctx)
        inner = QWidget()
        root = vbox(inner, (2, 2, 12, 2), 18)
        root.addWidget(label("Settings", "h1", size=32, weight=700))

        theme = panel()
        tl = vbox(theme, (24, 22, 24, 22), 6)
        tl.addWidget(label("Theme", "h2"))
        tl.addWidget(
            label(
                "The area around the live picture stays black in every theme, so colours in "
                "the picture always look the same.",
                "mut",
                wrap=True,
            )
        )
        grid = QGridLayout()
        grid.setSpacing(14)
        grid.setContentsMargins(0, 10, 0, 6)
        self.cards: dict[str, W.ThemeCard] = {}
        for i, key in enumerate(THEMES):
            card = W.ThemeCard(key)
            card.clicked.connect(lambda _=False, k=key: self.ctx.themes.choose(k))
            self.cards[key] = card
            grid.addWidget(card, i // 3, i % 3)
        tl.addLayout(grid)
        row = hbox(spacing=14)
        col = vbox()
        col.addWidget(label("Dim the screen while the camera is on", "strong"))
        col.addWidget(label("Switches to Theatre during capture, then back to your theme.", "mut"))
        row.addLayout(col, 1)
        self.dim = W.Switch("Dim the screen while the camera is on")
        self.dim.toggled.connect(self.ctx.themes.set_dim_while_capturing)
        row.addWidget(self.dim)
        tl.addLayout(row)
        root.addWidget(theme)

        src = panel()
        sl = vbox(src, (24, 22, 24, 22), 10)
        head = hbox(spacing=10)
        head.addWidget(label("Video source", "h2"))
        head.addStretch(1)
        self.look_again = button("Look again", "b", "find", self._look_again)
        self.look_again.setToolTip("Check again for capture cards and cameras")
        head.addWidget(self.look_again)
        sl.addLayout(head)
        self.sources_host = QWidget()
        self.sources = W.FlowLayout(self.sources_host, 14)
        sl.addWidget(self.sources_host)
        sl.addWidget(
            label(
                "Capture cards and USB scopes that your computer lists as a camera appear here "
                "as soon as they are plugged in, and your choice is remembered. Only one program "
                "can use a card at a time, so close other capture software first. "
                "Blackmagic cards and network streams are not built yet.",
                "mut",
                wrap=True,
            )
        )
        root.addWidget(src)
        root.addWidget(self._report_panel())
        root.addStretch(1)
        vbox(self).addWidget(scroll(inner))

    def refresh(self) -> None:
        themes = self.ctx.themes
        for key, card in self.cards.items():
            card.setChecked(key == themes.chosen)
            card.update()
        self.dim.blockSignals(True)
        self.dim.setChecked(themes.dim_while_capturing)
        self.dim.set_pos(1.0 if themes.dim_while_capturing else 0.0)
        self.dim.blockSignals(False)
        W.clear_layout(self.sources)
        current = self.ctx.source_id
        options = [("demo", "Demo picture", "A drawn picture, for trying the app")]
        options += [
            (cid, name, "Camera or capture card") for cid, name in system_camera.list_cameras()
        ]
        wanted = self.ctx.wanted_source
        if wanted and wanted[0] not in [o[0] for o in options]:
            options.append((wanted[0], wanted[1], "Not connected. Used again when it comes back"))
        for cid, name, detail in options:
            b = QPushButton()
            b.setProperty("kind", "card")
            b.setCheckable(True)
            b.setChecked(cid == current)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFixedSize(360, 86)
            b.setAccessibleName(name)
            lay = hbox(b, 14, 14)
            badge = label("")
            badge.setFixedSize(58, 58)
            badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            badge.setPixmap(W.art.icon_pixmap("cam", "#b4bcbc", 28))
            badge.setStyleSheet("background:#08090a;border-radius:8px;")
            col = QWidget()
            cl = vbox(col)
            cl.addWidget(label(name, "strong", wrap=True))
            cl.addWidget(label(detail, "mut"))
            lay.addWidget(badge)
            lay.addWidget(col, 1)
            W.passthrough(badge, col)
            b.clicked.connect(lambda _=False, c=cid: self._pick(c))
            self.sources.addWidget(b)

    # -- how reports look
    def _report_panel(self) -> QWidget:
        box = panel()
        lay = vbox(box, (24, 22, 24, 22), 12)
        lay.addWidget(label("Report", "h2"))
        lay.addWidget(
            label("These appear on every report, on screen, in print and in the PDF.", "mut")
        )
        self.rep = report.load_setup()
        self.hospital, self.address, self.footer = QLineEdit(), QLineEdit(), QLineEdit()
        for edit, caption, attr in (
            (self.hospital, "Hospital name", "hospital"),
            (self.address, "Address and phone", "address"),
            (self.footer, "Line at the foot of the report (optional)", "footer"),
        ):
            edit.setAccessibleName(caption)
            edit.setText(getattr(self.rep, attr))
            edit.textChanged.connect(lambda v, a=attr: self._set_report(a, v))
            lay.addWidget(label(caption))
            lay.addWidget(edit)
        row = hbox(spacing=8)
        row.addWidget(label("Pictures in a row"))
        self.per_row: dict[int, QPushButton] = {}
        for n in report.PICTURE_SIZES:
            chip = button(str(n), "chip", checkable=True)
            chip.setAccessibleName(f"{n} pictures in a row")
            chip.clicked.connect(lambda _=False, k=n: self._set_report("per_row", k))
            self.per_row[n] = chip
            row.addWidget(chip)
        row.addSpacing(24)
        self.rep_switches: dict[str, W.Switch] = {}
        for attr, text in (("show_pictures", "Show pictures"), ("show_reason", "Show the reason")):
            row.addWidget(label(text))
            sw = W.Switch(text)
            sw.toggled.connect(lambda on, a=attr: self._set_report(a, bool(on)))
            self.rep_switches[attr] = sw
            row.addWidget(sw)
            row.addSpacing(12)
        row.addStretch(1)
        lay.addLayout(row)
        logo_row = hbox(spacing=10)
        self.logo_view = QLabel()
        self.logo_view.setFixedHeight(56)
        self.logo_view.setStyleSheet("background:#ffffff;border-radius:8px;padding:4px;")
        logo_row.addWidget(self.logo_view)
        logo_row.addWidget(button("Choose a logo", "b", on_click=self._ask_logo))
        self.no_logo = button("Remove the logo", "b", on_click=self._remove_logo)
        logo_row.addWidget(self.no_logo)
        logo_row.addStretch(1)
        lay.addLayout(logo_row)
        self._show_report()
        return box

    def _set_report(self, attr: str, value) -> None:
        setattr(self.rep, attr, value)
        report.save_setup(self.rep)
        self._show_report()

    def _show_report(self) -> None:
        for n, chip in self.per_row.items():
            chip.setChecked(n == self.rep.per_row)
        for attr, sw in self.rep_switches.items():
            on = getattr(self.rep, attr)
            sw.blockSignals(True)
            sw.setChecked(on)
            sw.set_pos(1.0 if on else 0.0)
            sw.blockSignals(False)
        logo = report.load_logo()
        self.logo_view.setVisible(logo is not None)
        self.no_logo.setVisible(logo is not None)
        if logo is not None:
            self.logo_view.setPixmap(
                QPixmap.fromImage(logo).scaledToHeight(
                    48, Qt.TransformationMode.SmoothTransformation
                )
            )

    def _ask_logo(self) -> None:
        chosen, _ = QFileDialog.getOpenFileName(
            self, "Choose the hospital logo", "", "Pictures (*.png *.jpg *.jpeg *.bmp)"
        )
        if chosen:
            self.set_logo(Path(chosen))

    def set_logo(self, path: Path) -> None:
        try:
            report.set_logo(path)
        except (OSError, ValueError) as err:
            self.ctx.toast(str(err))
            return
        self._show_report()
        self.ctx.toast("Logo added to the report heading")

    def _remove_logo(self) -> None:
        report.clear_logo()
        self._show_report()

    def _look_again(self) -> None:
        self.ctx.cameras_changed()
        found = len(system_camera.list_cameras())
        self.ctx.toast(
            "No capture card or camera found."
            if not found
            else f"{found} capture card{'s' * (found != 1)} or camera{'s' * (found != 1)} found."
        )

    def _pick(self, cid: str) -> None:
        self.ctx.use_source(cid)
        self.refresh()
