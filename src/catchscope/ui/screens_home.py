"""Today, Library and Settings: the screens outside a case."""

from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFileDialog,
    QGridLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QWidget,
)

from catchscope import dicom_receive, hospital_number, pedal, report
from catchscope.capture import system_camera
from catchscope.model import DONE, REPORT_DUE, WAITING, Case, data_dir
from catchscope.theme import THEMES
from catchscope.ui import widgets as W
from catchscope.ui.learn_pedal import LearnPedal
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
                "The eight patients here at the start are samples. Patients you add are saved on "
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
        root.addWidget(self._pedal_panel())
        root.addWidget(self._number_panel())
        root.addWidget(self._report_panel())
        root.addWidget(self._xray_panel())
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
        self._show_receive()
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

    # -- the X-ray machine
    def _xray_panel(self) -> QWidget:
        box = panel()
        lay = vbox(box, (24, 22, 24, 22), 12)
        head = hbox(spacing=12)
        col = vbox(spacing=2)
        col.addWidget(label("Receive from the X-ray machine", "h2"))
        col.addWidget(
            label(
                "Lets an angiography machine or C-arm send its pictures here over the hospital "
                "network (DICOM). Pictures whose patient number matches the open case go into it; "
                "the rest wait until someone decides.",
                "mut",
                wrap=True,
            )
        )
        head.addLayout(col, 1)
        self.receive = W.Switch("Receive from the X-ray machine")
        self.receive.toggled.connect(lambda _on: self._apply_receive())
        head.addWidget(self.receive)
        lay.addLayout(head)
        row = hbox(spacing=16)
        self.receive_port, self.receive_title, self.receive_only = (
            QLineEdit(),
            QLineEdit(),
            QLineEdit(),
        )
        self.receive_only.setPlaceholderText("Any machine")
        for caption, editor, stretch in (
            ("Port", self.receive_port, 1),
            ("This computer's name (AE title)", self.receive_title, 2),
            ("Only accept from this machine's name", self.receive_only, 2),
        ):
            cell = QWidget()
            cl = vbox(cell, 0, 5)
            cap = QLabel(caption)
            cap.setBuddy(editor)
            editor.setAccessibleName(caption)
            cl.addWidget(cap)
            cl.addWidget(editor)
            editor.editingFinished.connect(self._apply_receive)
            row.addWidget(cell, stretch)
        lay.addLayout(row)
        self.receive_note = label("", wrap=True)
        lay.addWidget(self.receive_note)
        lay.addWidget(
            label(
                "DICOM sending has no password and is not encrypted. Use it on the hospital's own "
                "network only, never across the internet. The machine's engineer enters this "
                "computer's address, port and name on the machine as a storage destination.",
                "mut",
                wrap=True,
            )
        )
        return box

    def _apply_receive(self) -> None:
        try:
            port = int(self.receive_port.text().strip())
        except ValueError:
            port = dicom_receive.DEFAULT_PORT
        self.ctx.set_receiving(
            self.receive.isChecked(), port, self.receive_title.text(), self.receive_only.text()
        )
        self._show_receive()

    def _show_receive(self) -> None:
        on, port, title, only_from = self.ctx.receive_settings()
        for editor, text in (
            (self.receive_port, str(port)),
            (self.receive_title, title),
            (self.receive_only, only_from),
        ):
            if editor.text() != text:
                editor.setText(text)
        self.receive.blockSignals(True)
        self.receive.setChecked(on)
        self.receive.set_pos(1.0 if on else 0.0)
        self.receive.blockSignals(False)
        waiting = len(dicom_receive.waiting())
        if self.ctx.receive_problem:
            said = f"Not receiving: {self.ctx.receive_problem}"
        elif on:
            where = " or ".join(dicom_receive.own_addresses()) or "this computer's network address"
            said = (
                f"Receiving. On the X-ray machine enter address {where}, port {port}, name {title}."
            )
        else:
            said = "Off. Nothing can be sent to this computer."
        if waiting:
            said += f" {waiting} file{'s' * (waiting != 1)} waiting to be filed under a patient."
        self.receive_note.setText(said)

    # -- the foot pedal
    def _pedal_panel(self) -> QWidget:
        box = panel()
        lay = vbox(box, (24, 22, 24, 22), 12)
        head = hbox(spacing=10)
        head.addWidget(label("Foot pedal", "h2"))
        head.addStretch(1)
        self.learn = button("Learn a pedal", "b", on_click=self._learn_pedal)
        self.learn.setToolTip("Press your pedal once and choose what it does")
        head.addWidget(self.learn)
        lay.addLayout(head)
        lay.addWidget(
            label(
                "Works on the Capture step while CatchScope is the window in front. "
                "Close other capture software, which may take the pedal press for itself.",
                "mut",
                wrap=True,
            )
        )
        self.pedal_host = QWidget()
        self.pedal_rows = vbox(self.pedal_host, 0, 10)
        lay.addWidget(self.pedal_host)
        self._show_pedals()
        return box

    def _show_pedals(self) -> None:
        W.clear_layout(self.pedal_rows)
        self.pedal_chips: list[dict[str, QPushButton]] = []
        self.pedal_removes: list[QPushButton] = []
        pedals = pedal.load_pedals()
        for p in pedals:
            host = QWidget()
            row = hbox(host, 0, 8)
            name = label(p.name, "strong")
            name.setMinimumWidth(170)
            row.addWidget(name)
            chips = {}
            for action, text in pedal.ACTIONS.items():
                chip = button(text, "chip", checkable=True)
                chip.setChecked(p.action == action)
                chip.setAccessibleName(f"{p.name}: {text}")
                chip.clicked.connect(lambda _=False, q=p, a=action: self._set_pedal(q, a))
                chips[action] = chip
                row.addWidget(chip)
            row.addStretch(1)
            gone = button("Remove", "b", on_click=lambda _=False, q=p: self._forget_pedal(q))
            row.addWidget(gone)
            self.pedal_chips.append(chips)
            self.pedal_removes.append(gone)
            self.pedal_rows.addWidget(host)
        if not pedals:
            self.pedal_rows.addWidget(label("No pedal is set up. Choose Learn a pedal.", "mut"))

    def _set_pedal(self, p: pedal.Pedal, action: str) -> None:
        pedal.assign(pedal.Pedal(p.code, p.kind, action))
        # Rebuilding would delete the chip being clicked, so wait until the click is over.
        QTimer.singleShot(0, self, self._show_pedals)

    def _forget_pedal(self, p: pedal.Pedal) -> None:
        pedal.forget(p)
        QTimer.singleShot(0, self, self._show_pedals)

    def _learn_pedal(self) -> None:
        self.learning = LearnPedal(self)
        self.learning.accepted.connect(self._learned)
        self.learning.open()

    def _learned(self) -> None:
        p = self.learning.learned
        pedal.assign(p)
        self._show_pedals()
        self.ctx.toast(f"{p.name} is set: {pedal.ACTIONS[p.action].lower()}.")

    # -- the hospital number
    def _number_panel(self) -> QWidget:
        box = panel()
        lay = vbox(box, (24, 22, 24, 22), 12)
        lay.addWidget(label("Hospital number", "h2"))
        lay.addWidget(
            label(
                "New patients must have a number of this kind. Cases already begun keep theirs.",
                "mut",
                wrap=True,
            )
        )
        self.num = hospital_number.load_format()
        host = QWidget()
        flow = W.FlowLayout(host, 8)
        self.num_kinds: dict[str, QPushButton] = {}
        for kind, text in hospital_number.KINDS.items():
            chip = button(text, "chip", checkable=True)
            chip.clicked.connect(lambda _=False, k=kind: self._set_number_kind(k))
            self.num_kinds[kind] = chip
            flow.addWidget(chip)
        lay.addWidget(host)
        row = hbox(spacing=10)
        self.num_prefix = QLineEdit()
        self.num_prefix.setMaxLength(8)
        self.num_prefix.setFixedWidth(130)
        self.num_prefix.setAccessibleName("Letters before the dash")
        self.num_prefix.textEdited.connect(self._set_number_prefix)
        self.num_counts: dict[str, QComboBox] = {}
        self.num_parts: dict[str, list[QWidget]] = {}
        for attr, text, most in (
            ("prefix", "Letters before the dash", 0),
            ("letters", "Number of letters", hospital_number.MAX_LETTERS),
            ("digits", "Number of digits", hospital_number.MAX_DIGITS),
        ):
            caption = label(text)
            if attr == "prefix":
                edit: QWidget = self.num_prefix
            else:
                edit = QComboBox()
                edit.addItems([str(n) for n in range(1, most + 1)])
                edit.setFixedWidth(90)
                edit.setAccessibleName(text)
                edit.activated.connect(lambda i, a=attr: self._set_number(a, i + 1))
                self.num_counts[attr] = edit
            self.num_parts[attr] = [caption, edit]
            row.addWidget(caption)
            row.addWidget(edit)
        row.addStretch(1)
        lay.addLayout(row)
        self.num_rule = label("", "strong", wrap=True)
        lay.addWidget(self.num_rule)
        self._show_number()
        return box

    def _set_number_kind(self, kind: str) -> None:
        if kind != self.num.kind:
            self.num.kind = kind
            if kind in hospital_number.STARTS:
                letters, self.num.digits = hospital_number.STARTS[kind]
                self.num.letters = letters or self.num.letters
        self._number_changed()

    def _set_number(self, attr: str, value: int) -> None:
        setattr(self.num, attr, value)
        self._number_changed()

    def _set_number_prefix(self, text: str) -> None:
        self.num.prefix = hospital_number.clean_prefix(text)
        self._number_changed()

    def _number_changed(self) -> None:
        hospital_number.save_format(self.num)
        self._show_number()

    def _show_number(self) -> None:
        kind = self.num.kind
        for k, chip in self.num_kinds.items():
            chip.setChecked(k == kind)
        shown = {
            "prefix": kind == hospital_number.GILEAD,
            "letters": kind == hospital_number.LETTERS,
            "digits": kind != hospital_number.ANY,
        }
        for attr, parts in self.num_parts.items():
            for part in parts:
                part.setVisible(shown[attr])
        for attr, box in self.num_counts.items():
            box.setCurrentIndex(getattr(self.num, attr) - 1)
        if self.num_prefix.text() != self.num.prefix:
            self.num_prefix.setText(self.num.prefix)
        rule = self.num.rule
        self.num_rule.setText(
            rule[0].upper() + rule[1:] + "." if rule else "Any letters, digits and signs."
        )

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
        system_camera.forget_failures()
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
