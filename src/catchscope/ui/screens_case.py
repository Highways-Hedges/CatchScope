"""The five steps of a case: Patient, Capture, Pick, Report, Hand over."""

from __future__ import annotations

import tempfile
import uuid
from pathlib import Path

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QRect, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QImage, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFileDialog,
    QGridLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMenu,
    QPlainTextEdit,
    QPushButton,
    QSlider,
    QTextBrowser,
    QWidget,
)

from catchscope import art, dicom, dicom_receive, pedal, picture
from catchscope.capture import voice
from catchscope.capture.demo_scope import DemoScopeCamera
from catchscope.capture.recorder import EXTENSION, VideoRecorder
from catchscope.capture.voice import VoiceRecorder
from catchscope.export import Include, plan_export
from catchscope.hospital_number import load_format
from catchscope.model import CONSULTANTS, PICTURE_TYPES, VIDEO_TYPES
from catchscope.organs import PROCEDURES, ROOMS
from catchscope.report import build_document, write_for_word, write_pdf
from catchscope.stream import SecondScreen
from catchscope.ui import widgets as W
from catchscope.ui.screens_home import Screen, scroll
from catchscope.ui.widgets import T, button, hbox, label, panel, vbox


def field(caption: str, editor: QWidget) -> QWidget:
    box = QWidget()
    lay = vbox(box, 0, 5)
    cap = QLabel(caption)
    cap.setBuddy(editor)
    lay.addWidget(cap)
    lay.addWidget(editor)
    editor.setAccessibleName(caption)
    return box


def text_area(lines: int, placeholder: str = "") -> QPlainTextEdit:
    e = QPlainTextEdit()
    e.setPlaceholderText(placeholder)
    e.setTabChangesFocus(True)
    e.setFixedHeight(22 * lines + 24)
    return e


def set_text(editor: QPlainTextEdit | QLineEdit, text: str) -> None:
    """Set text without moving the cursor when nothing changed."""
    current = editor.toPlainText() if isinstance(editor, QPlainTextEdit) else editor.text()
    if current != text:
        editor.blockSignals(True)
        editor.setPlainText(text) if isinstance(editor, QPlainTextEdit) else editor.setText(text)
        editor.blockSignals(False)


class PatientScreen(Screen):
    def __init__(self, ctx) -> None:
        super().__init__(ctx)
        root = hbox(self, 0, 18)
        left = panel()
        inner = QWidget()
        ll = vbox(inner, (26, 24, 26, 24), 20)
        head = hbox(spacing=10)
        head.addWidget(label("Who and what", "h1"))
        head.addStretch(1)
        head.addWidget(button("Find in hospital system", "b", "link", self._find))
        ll.addLayout(head)

        self.name, self.age, self.number = QLineEdit(), QLineEdit(), QLineEdit()
        self.name.setPlaceholderText("Type a name")
        self.age.setPlaceholderText("46, female")
        row = hbox(spacing=16)
        row.addWidget(field("Full name", self.name), 2)
        row.addWidget(field("Age and sex", self.age), 1)
        row.addWidget(field("Hospital number", self.number), 1)
        ll.addLayout(row)
        self.number_note = label("", "mut", wrap=True)
        self.number_note.setAlignment(Qt.AlignmentFlag.AlignRight)
        ll.addWidget(self.number_note)

        rooms = hbox(spacing=8)
        rooms.addWidget(label("Procedure", "h2"))
        rooms.addSpacing(10)
        self.rooms: dict[str, QPushButton] = {}
        self._room = ROOMS[0]
        self._room_case: str | None = None
        room_group = QButtonGroup(self)
        for room in ROOMS:
            chip = button(room, "chip", checkable=True)
            chip.setAccessibleName(f"{room} procedures")
            chip.clicked.connect(lambda _=False, r=room: self._pick_room(r))
            room_group.addButton(chip)
            rooms.addWidget(chip)
            self.rooms[room] = chip
        rooms.addStretch(1)
        ll.addLayout(rooms)
        self.proc_row = hbox(spacing=12)
        self.procs: dict[str, QPushButton] = {}
        self.proc_art: dict[str, QLabel] = {}
        group = QButtonGroup(self)
        for key, proc in PROCEDURES.items():
            b = QPushButton()
            b.setProperty("kind", "card")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setMinimumHeight(196)
            b.setAccessibleName(f"{proc.name}, {proc.views_label}")
            bl = vbox(b, (16, 14, 16, 14), 2)
            pic = QLabel()
            pic.setAlignment(Qt.AlignmentFlag.AlignCenter)
            name, views = label(proc.name, "strong"), label(proc.views_label, "mut")
            bl.addWidget(pic, 1)
            bl.addWidget(name)
            bl.addWidget(views)
            W.passthrough(pic, name, views)
            b.clicked.connect(lambda _=False, k=key: self._pick_proc(k))
            group.addButton(b)
            self.procs[key], self.proc_art[key] = b, pic
            b.setMaximumWidth(300)
            self.proc_row.addWidget(b, 1)
        self.proc_row.addStretch(0)
        ll.addLayout(self.proc_row)

        self.consultant = QComboBox()
        self.consultant.setEditable(True)
        self.consultant.addItems(CONSULTANTS)
        self.referred = QLineEdit()
        self.referred.setPlaceholderText("Optional")
        row2 = hbox(spacing=16)
        row2.addWidget(field("Consultant", self.consultant))
        row2.addWidget(field("Referred by", self.referred))
        ll.addLayout(row2)
        self.reason = text_area(2)
        ll.addWidget(field("Reason for the procedure", self.reason))
        ll.addStretch(1)
        vbox(left).addWidget(scroll(inner))
        root.addWidget(left, 1)

        aside = panel("soft")
        aside.setFixedWidth(372)
        al = vbox(aside, 26, 16)
        self.ask = label("", "h2", wrap=True)
        al.addWidget(self.ask)
        card = panel("card")
        cl = vbox(card, 22, 2)
        self.c_name = label("", "big", wrap=True)
        self.c_age = label("", size=20)
        self.c_num = label("", size=20, weight=700)
        self.c_proc = label("", size=18, weight=600)
        self.c_doc = label("", "mut")
        for w in (self.c_name, self.c_age, self.c_num):
            cl.addWidget(w)
        cl.addSpacing(14)
        cl.addWidget(self.c_proc)
        cl.addWidget(self.c_doc)
        al.addWidget(card)
        self.tell = label("", wrap=True)
        al.addWidget(self.tell)
        al.addStretch(1)
        self.open_camera = button(
            "Yes, open the camera",
            "p",
            "next",
            lambda: self.ctx.go("capture"),
            icon_after=True,
            min_height=62,
        )
        al.addWidget(self.open_camera)
        root.addWidget(aside)

        self.name.textChanged.connect(lambda v: self._edit("name", v))
        self.age.textChanged.connect(lambda v: self._edit("age_sex", v))
        self.number.textChanged.connect(lambda v: self._edit("number", v))
        self.number.editingFinished.connect(self._tidy_number)
        self.referred.textChanged.connect(lambda v: self._edit("referred_by", v))
        self.consultant.currentTextChanged.connect(lambda v: self._edit("consultant", v))
        self.reason.textChanged.connect(lambda: self._edit("reason", self.reason.toPlainText()))

    def _find(self) -> None:
        self.ctx.toast("Not linked to a hospital system yet. Type the details in.")

    def _edit(self, attr: str, value: str) -> None:
        case = self.state.case
        if case is None:
            return
        setattr(case, attr, value)
        self._confirm()
        self.ctx.refresh_header()

    def _tidy_number(self) -> None:
        """Runs when the user leaves the number: capitals, spaces, and Gilead's zeros."""
        case = self.state.case
        if case is not None and not case.begun:  # an accepted number is never rewritten
            self.number.setText(load_format().tidy(case.number))

    def leave(self) -> None:
        self._tidy_number()

    def _pick_room(self, room: str) -> None:
        """Show another room's procedures. Nothing is chosen until one is pressed."""
        self._room = room
        self._show_room()

    def _show_room(self) -> None:
        for room, chip in self.rooms.items():
            chip.setChecked(room == self._room)
        for key, b in self.procs.items():
            b.setVisible(PROCEDURES[key].room == self._room)

    def _pick_proc(self, key: str) -> None:
        case = self.state.case
        if (case.shots or case.clips) and key != case.proc:
            self.ctx.toast("This case already has pictures, so the procedure cannot be changed.")
        else:
            case.set_procedure(key)
        self._room = case.procedure.room
        self.refresh()
        self.ctx.refresh_header()

    def _confirm(self) -> None:
        case = self.state.case
        ok = case.ready
        self.ask.setText("Is this the right person?" if ok else "Fill in the details first")
        self.tell.setText(
            "Ask the patient to say their name, then check it against the wristband."
            if ok
            else case.needed
        )
        fmt = load_format()
        wrong = bool(case.number.strip()) and not case.begun and not fmt.fits(fmt.tidy(case.number))
        self.number_note.setText(f"The hospital number must be {fmt.rule}." if wrong else "")
        self.number_note.setVisible(wrong)
        self.c_name.setText(case.name or "New patient")
        self.c_age.setText(case.age_sex)
        self.c_num.setText(case.number if case.begun else load_format().tidy(case.number))
        self.c_proc.setText(case.procedure.name)
        self.c_doc.setText(case.consultant)
        self.open_camera.setEnabled(ok)

    def refresh(self) -> None:
        case = self.state.case
        if case is None:
            return
        self.number.setPlaceholderText(load_format().example or "H-00000")
        set_text(self.name, case.name)
        set_text(self.age, case.age_sex)
        set_text(self.number, case.number)
        set_text(self.referred, case.referred_by)
        set_text(self.reason, case.reason)
        self.consultant.blockSignals(True)
        self.consultant.setCurrentText(case.consultant)
        self.consultant.blockSignals(False)
        if self._room_case != case.id:  # a case opens on the room of its own procedure
            self._room_case, self._room = case.id, case.procedure.room
        for key, b in self.procs.items():
            b.setChecked(key == case.proc)
            self.proc_art[key].setPixmap(art.organ_pixmap(PROCEDURES[key], T(), 112))
        self._show_room()
        self._confirm()


class CaptureScreen(Screen):
    def __init__(self, ctx) -> None:
        super().__init__(ctx)
        self.busy = False
        self._shown_size = (0, 0)
        self._fly: QLabel | None = None
        root = hbox(self, 0, 18)
        left = vbox(spacing=14)
        self.stage = W.Stage()
        left.addWidget(self.stage, 1)

        bar = panel()
        bl = hbox(bar, (16, 8, 16, 8), 14)
        self.shutter = W.Shutter()
        self.shutter.clicked.connect(self.snap)
        bl.addWidget(self.shutter)
        col = vbox()
        col.addStretch(1)
        col.addWidget(label("Photo", size=18, weight=700))
        self.photo_keys = label("", "mut")
        col.addWidget(self.photo_keys)
        col.addStretch(1)
        bl.addLayout(col)
        self.record = button("Record", "b", on_click=self.toggle_recording, min_height=56)
        self.record.setToolTip("Start or stop a video recording (R)")
        bl.addWidget(self.record)
        self.recorder = VideoRecorder(self)
        self.recorder.failed.connect(self._recording_failed)
        self._clock = QTimer(self)
        self._clock.setInterval(500)
        self._clock.timeout.connect(self._show_clock)
        self._retry = QTimer(self)
        self._retry.setInterval(3000)
        self._retry.timeout.connect(self._try_again)
        self.freeze = button(
            "Freeze", "b", "pause", self._toggle_freeze, checkable=True, min_height=56
        )
        bl.addWidget(self.freeze)
        self.picture_button = button(
            "Picture", "b", "cog", self._toggle_tools, checkable=True, min_height=56
        )
        self.picture_button.setToolTip("Flip, grey, invert, zoom, text and profiles")
        bl.addWidget(self.picture_button)
        self.full_button = button("Full size", "b", on_click=self.toggle_full, min_height=56)
        self.full_button.setToolTip("Give the whole screen to the live picture (F)")
        bl.addWidget(self.full_button)
        self.tray_host = QWidget()
        self.tray_host.setFixedHeight(70)
        self.tray_host.setMinimumWidth(80)
        self.tray = hbox(self.tray_host, 0, 9)
        bl.addWidget(self.tray_host, 1)
        bl.addWidget(button("Finish", "b", on_click=lambda: self.ctx.go("review"), min_height=56))
        self.tools = self._build_tools()
        self.tools.hide()
        left.addWidget(self.tools)
        self.bar = bar
        left.addWidget(bar)
        root.addLayout(left, 1)
        self._left = left
        self.stage.double_clicked.connect(self.toggle_full)

        aside = self.aside = panel()
        aside.setFixedWidth(330)
        al = vbox(aside, 20, 8)
        head = hbox()
        head.addWidget(label("View map", "h2"))
        head.addStretch(1)
        self.count = label("", "strong")
        head.addWidget(self.count)
        al.addLayout(head)
        self.progress = W.ProgressBar()
        al.addWidget(self.progress)
        self.map = W.OrganMap()
        self.map.picked.connect(self._pick_site)
        al.addWidget(self.map, 1)
        self.draft_note = label("", "mut", wrap=True)
        al.addWidget(self.draft_note)
        box = panel("inset", shadow=False)
        bx = vbox(box, (16, 12, 16, 12), 0)
        self.site_hint = label("", "mut")
        self.site_name = label("", size=21, weight=700, wrap=True)
        bx.addWidget(self.site_hint)
        bx.addWidget(self.site_name)
        al.addWidget(box)
        root.addWidget(aside)

        self.space = QShortcut(QKeySequence(Qt.Key.Key_Space), self)
        self.space.setContext(Qt.ShortcutContext.WindowShortcut)
        self.space.activated.connect(self.snap)
        self.space.setEnabled(False)
        self.key_r = QShortcut(QKeySequence(Qt.Key.Key_R), self)
        self.key_r.setContext(Qt.ShortcutContext.WindowShortcut)
        self.key_r.activated.connect(self.toggle_recording)
        self.key_r.setEnabled(False)
        self.key_f = QShortcut(QKeySequence(Qt.Key.Key_F), self)
        self.key_esc = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        for key, slot in ((self.key_f, self.toggle_full), (self.key_esc, self._leave_full)):
            key.setContext(Qt.ShortcutContext.WindowShortcut)
            key.activated.connect(slot)
            key.setEnabled(False)
        for key in (self.space, self.key_r):
            key.setAutoRepeat(False)  # holding it down is one press, not thirty
        self.pedals: list[pedal.Pedal] = []
        self.pedal_keys: list[QShortcut] = []

    # -- the foot pedal
    def _press(self, action: str) -> None:
        self.toggle_recording() if action == pedal.VIDEO else self.snap()

    def pedal_click(self, code: int) -> bool:
        """A pedal that acts as a mouse button. True if the click belonged to one."""
        for p in self.pedals:
            if p.kind == pedal.MOUSE and p.code == code:
                self._press(p.action)
                return True
        return False

    def _pedals_on(self) -> None:
        self._pedals_off()
        self.pedals = pedal.load_pedals()
        for p in self.pedals:
            if p.kind != pedal.KEY:
                continue
            key = QShortcut(p.keys, self)
            key.setContext(Qt.ShortcutContext.WindowShortcut)
            key.setAutoRepeat(False)
            key.activated.connect(lambda a=p.action: self._press(a))
            self.pedal_keys.append(key)
        # Two shortcuts on one key cancel each other out in Qt, so the pedal's choice wins.
        taken = [p.keys for p in self.pedals if p.kind == pedal.KEY]
        for key in (self.space, self.key_r, self.key_f, self.key_esc):
            key.setEnabled(key.key() not in taken)
        names = [p.name for p in self.pedals if p.action == pedal.PHOTO]
        if self.space.isEnabled():
            names.append("Space")
        self.photo_keys.setText(" or ".join(names[-2:]))

    def _pedals_off(self) -> None:
        for key in self.pedal_keys:
            key.setEnabled(False)
            key.deleteLater()
        self.pedal_keys, self.pedals = [], []
        for key in (self.space, self.key_r, self.key_f, self.key_esc):
            key.setEnabled(False)

    # -- the picture tools
    def _build_tools(self) -> QWidget:
        self.setup = picture.load_current()
        box = panel()
        inner = QWidget()
        vbox(box, (16, 12, 16, 12)).addWidget(inner)
        flow = W.FlowLayout(inner, 10)
        self.chips: dict[str, QPushButton] = {}
        for attr, text in (
            ("flip_h", "Flip sideways"),
            ("flip_v", "Flip upside down"),
            ("grey", "Grey"),
            ("invert", "Invert colours"),
        ):
            chip = button(text, "chip", checkable=True)
            chip.clicked.connect(lambda on=False, a=attr: self._set(a, bool(on)))
            self.chips[attr] = chip
            flow.addWidget(chip)
        zoom = QWidget()
        zl = hbox(zoom, 0, 8)
        zl.addWidget(label("Zoom"))
        self.zoom = QSlider(Qt.Orientation.Horizontal)
        self.zoom.setRange(10, int(picture.MAX_ZOOM * 10))
        self.zoom.setFixedWidth(150)
        self.zoom.setAccessibleName("Zoom")
        self.zoom.valueChanged.connect(lambda v: self._set("zoom", v / 10))
        self.zoom_value = label("1.0x", "strong")
        self.zoom_value.setFixedWidth(40)
        zl.addWidget(self.zoom)
        zl.addWidget(self.zoom_value)
        flow.addWidget(zoom)
        self.overlay = QLineEdit()
        self.overlay.setPlaceholderText("Text on the picture")
        self.overlay.setAccessibleName("Text on the picture")
        self.overlay.setMaxLength(picture.MAX_TEXT)
        self.overlay.setFixedWidth(230)
        self.overlay.textChanged.connect(lambda v: self._set("text", v))
        flow.addWidget(self.overlay)
        flow.addWidget(button("Reset", "chip", on_click=self.reset_picture))
        self.profiles = QComboBox()
        self.profiles.setAccessibleName("Profiles")
        self.profiles.setFixedWidth(240)
        self.profiles.activated.connect(self._profile_chosen)
        flow.addWidget(self.profiles)
        flow.addWidget(button("Save profile", "chip", on_click=self._ask_profile_name))
        self.delete_profile = button("Delete profile", "chip", on_click=self._delete_profile)
        flow.addWidget(self.delete_profile)
        self.second = SecondScreen(self)
        self.second.viewers_changed.connect(lambda _n: self._show_second())
        self.second_button = button("Second screen", "chip", checkable=True)
        self.second_button.setToolTip(
            "Show the live picture on another PC or TV on this network, for this case only"
        )
        self.second_button.clicked.connect(lambda on=False: self.set_second_screen(bool(on)))
        flow.addWidget(self.second_button)
        self.second_note = label("", "mut")
        self.second_note.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        flow.addWidget(self.second_note)
        self._fill_profiles()
        self._show_setup()
        self._show_second()
        return box

    # -- second screen
    def set_second_screen(self, on: bool) -> None:
        if on:
            try:
                address = self.second.start()
            except OSError as err:
                self.ctx.toast(f"The second screen could not be started: {err}")
            else:
                self.ctx.toast(f"Second screen is on. Open {address} on the other screen.")
        else:
            self.second.stop()
        self._show_second()
        self._show_source_text()

    def _show_second(self) -> None:
        on = self.second.running
        self.second_button.setChecked(on)
        n = self.second.viewers
        self.second_note.setText(
            f"Open {self.second.address()} in a browser on this network. "
            f"{n} screen{'s' * (n != 1)} watching. View only, not for the internet."
            if on
            else ""
        )
        self.second_note.setVisible(on)

    def _toggle_tools(self) -> None:
        self.tools.setVisible(self.picture_button.isChecked())

    def _set(self, attr: str, value) -> None:
        setattr(self.setup, attr, value)
        self.setup.__post_init__()
        picture.save_current(self.setup)
        self._show_setup()

    def reset_picture(self) -> None:
        self.setup = picture.PictureSetup()
        picture.save_current(self.setup)
        self._show_setup()

    def _show_setup(self) -> None:
        """Make the controls and the note on the picture match the set-up."""
        s = self.setup
        for attr, chip in self.chips.items():
            chip.setChecked(getattr(s, attr))
        for box, value in ((self.zoom, round(s.zoom * 10)), (self.overlay, s.text)):
            box.blockSignals(True)
            box.setValue(value) if box is self.zoom else set_text(box, value)
            box.blockSignals(False)
        self.zoom_value.setText(f"{s.zoom:.1f}x")
        self.picture_button.setText("Picture" if s.plain else "Picture •")
        self._show_source_text()

    def _show_source_text(self) -> None:
        info = self.ctx.source.info()
        lines = [info.name, info.detail()]
        if not self.setup.plain:
            lines.append(self.setup.summary() + ". Saved as shown.")
        if self.second.running:
            lines.append("Second screen is on: " + self.second.address())
        self.stage.source_text = "\n".join(lines)
        self.stage.update()

    # -- profiles
    def _fill_profiles(self, select: str = "") -> None:
        self._profile_list = picture.load_profiles()
        self.profiles.blockSignals(True)
        self.profiles.clear()
        self.profiles.addItem("Profiles" if self._profile_list else "No profiles yet")
        for p in self._profile_list:
            self.profiles.addItem(p.name)
        self.profiles.setCurrentIndex(max(0, self.profiles.findText(select)) if select else 0)
        self.profiles.blockSignals(False)
        self.delete_profile.setEnabled(self.profiles.currentIndex() > 0)

    def _profile_chosen(self, index: int) -> None:
        self.delete_profile.setEnabled(index > 0)
        if index > 0:
            self.use_profile(self._profile_list[index - 1].name)

    def use_profile(self, name: str) -> None:
        profile = next((p for p in picture.load_profiles() if p.name == name), None)
        if profile is None:
            return
        self.setup = picture.PictureSetup.from_dict(profile.picture.to_dict())
        picture.save_current(self.setup)
        if profile.source and profile.source[0] != self.ctx.source_id:
            self.ctx.use_source(profile.source[0])  # says so itself if the card is not connected
        self._fill_profiles(name)
        self._show_setup()

    def _ask_profile_name(self) -> None:
        current = self.profiles.currentText() if self.profiles.currentIndex() > 0 else ""
        name, ok = QInputDialog.getText(
            self,
            "Save profile",
            "Name for this set-up, for example the scope or the room:",
            text=current,
        )
        if ok:
            self.save_profile(name)

    def save_profile(self, name: str) -> None:
        source = self.ctx.wanted_source if self.ctx.source_id not in ("demo", "custom") else None
        try:
            profile = picture.save_profile(name, self.setup, source)
        except ValueError as err:
            self.ctx.toast(str(err))
            return
        self._fill_profiles(profile.name)
        self.ctx.toast(f"Profile “{profile.name}” saved")

    def _delete_profile(self) -> None:
        if self.profiles.currentIndex() > 0:
            name = self.profiles.currentText()
            picture.delete_profile(name)
            self._fill_profiles()
            self.ctx.toast(f"Profile “{name}” deleted")

    # -- full size
    def toggle_full(self) -> None:
        self.ctx.set_full_video(not self.ctx.full_video)

    def _leave_full(self) -> None:
        self.ctx.set_full_video(False)

    def show_full(self, on: bool) -> None:
        """Called by the window: hide everything on this screen but the picture."""
        self.aside.setVisible(not on)
        self.bar.setVisible(not on)
        self.tools.setVisible(not on and self.picture_button.isChecked())
        self.layout().setSpacing(0 if on else 18)

    def _on_frame(self, image: QImage) -> None:
        """Every frame passes here: changed as set up, then shown and recorded."""
        shown = self.setup.apply(image)
        self.stage.show_frame(shown)
        self.recorder.add_frame(shown)
        self.second.push(shown)
        self._note_size(image)

    # -- recording
    def toggle_recording(self) -> None:
        if self.recorder.recording:
            self.stop_recording()
            return
        case = self.state.case
        frame = self.stage.frame
        if case is None:
            return
        if frame is None:
            self.ctx.toast("There is no picture to record. Check the video source.")
            return
        number = len(case.clips) + 1
        path = case.folder / f"video {number:02d} {uuid.uuid4().hex[:6]}{EXTENSION}"
        try:
            self.recorder.start(path, frame.size(), self.ctx.source.info().fps or 25)
        except (OSError, ValueError, RuntimeError, ImportError) as err:
            # ImportError: on Linux the video libraries listed in the README are missing.
            self.ctx.toast(f"Recording could not start: {err}")
            return
        self._clock.start()
        self._show_clock()
        self._record_look(True)

    def stop_recording(self) -> None:
        if not self.recorder.recording:
            return
        path = self.recorder.path
        seconds = self.recorder.stop()
        self._after_recording()
        if path.exists() and path.stat().st_size > 0:
            clip = self.state.add_clip(path, seconds)
            self.ctx.toast(f"Video saved, {clip.length}")
        else:
            self.ctx.toast("The video could not be saved.")

    def _recording_failed(self, reason: str) -> None:
        path = self.recorder.path
        self._after_recording()
        if path is not None and path.exists() and path.stat().st_size > 0:
            self.state.add_clip(path, 0.0)
        self.ctx.toast(f"Recording stopped: {reason}")

    def _after_recording(self) -> None:
        self._clock.stop()
        self.stage.recording_text = ""
        self.stage.update()
        self._record_look(False)

    def _record_look(self, on: bool) -> None:
        self.record.setText("Stop" if on else "Record")
        self.record.setProperty("kind", "rec" if on else "b")
        self.record.style().unpolish(self.record)
        self.record.style().polish(self.record)

    def _show_clock(self) -> None:
        whole = int(self.recorder.elapsed())
        self.stage.recording_text = f"REC {whole // 60}:{whole % 60:02d}"
        self.stage.update()

    # -- coming and going
    def enter(self) -> None:
        src = self.ctx.source
        src.frame_ready.connect(self._on_frame)
        src.signal_lost.connect(self._lost)
        self.stage.frame = None
        self.stage.frozen = False
        case = self.state.case
        xray = case is not None and case.procedure.xray  # an X-ray picture is never cut
        self.stage.octagon = isinstance(src, DemoScopeCamera) and not xray
        self.freeze.setChecked(False)
        self._pedals_on()
        self.ctx.themes.set_capturing(True)
        try:
            src.start()
        except Exception as err:  # a camera that will not open must not stop the app
            self._lost(str(err))

    def leave(self) -> None:
        self.stop_recording()  # a recording never runs on after the camera screen closes
        if self.second.running:  # the second screen is for one case and never left on
            self.set_second_screen(False)
        self.ctx.set_full_video(False)
        self._pedals_off()
        src = self.ctx.source
        src.stop()
        for sig, slot in (
            (src.frame_ready, self._on_frame),
            (src.signal_lost, self._lost),
        ):
            try:
                sig.disconnect(slot)
            except (RuntimeError, TypeError):
                pass
        self._retry.stop()
        self.ctx.themes.set_capturing(False)

    def _note_size(self, image: QImage) -> None:
        """Show the true picture size once the card is sending, not a guess."""
        if (image.width(), image.height()) != self._shown_size:
            self._shown_size = (image.width(), image.height())
            self._show_source_text()

    def _lost(self, reason: str) -> None:
        self.stage.frame = None
        self.stage.message = f"No picture. {reason}."
        if self.ctx.source_id not in ("demo", "custom"):
            self.stage.message += "\nCatchScope tries again by itself every few seconds."
            words = getattr(self.ctx.source, "system_message", "")
            if words:  # the exact words help whoever is asked to find the fault
                self.stage.message += f"\nSystem message: {words}"
            self._retry.start()
        self.stage.update()

    def _try_again(self) -> None:
        """Runs every few seconds while there is no picture from a real card."""
        if self.stage.frame is not None:
            self._retry.stop()
            return
        # If the card opens, the window leaves and enters this screen with the new source.
        self.ctx.reopen_source()

    def _toggle_freeze(self) -> None:
        self.stage.frozen = self.freeze.isChecked()
        self.freeze.setText("Unfreeze" if self.stage.frozen else "Freeze")
        self.stage.update()

    def _pick_site(self, k: int) -> None:
        self.state.site = k
        self.refresh()

    # -- taking a photo
    def snap(self) -> None:
        frame = self.stage.frame
        if self.busy or self.state.case is None:
            return
        if frame is None:
            self.ctx.toast("There is no picture to save. Check the video source.")
            return
        image = QImage(frame)
        self.stage.flash()
        if not (W.ANIMATE and self.isVisible()):
            self._keep(image)
            return
        self.busy = True
        fly = QLabel(self.ctx.root)
        fly.setPixmap(art.oct_pixmap(image, 80))
        fly.setScaledContents(True)
        r = self.stage.picture_rect().toRect()
        start = QRect(self.stage.mapTo(self.ctx.root, r.topLeft()), r.size())
        end = QRect(
            self.tray_host.mapTo(self.ctx.root, self.tray_host.rect().topLeft()),
            fly.pixmap().deviceIndependentSize().toSize(),
        )
        end.moveTop(end.top() + 2)
        fly.setGeometry(start)
        fly.show()
        fly.raise_()
        anim = QPropertyAnimation(fly, b"geometry", fly)
        anim.setDuration(520)
        anim.setEasingCurve(QEasingCurve.Type.InOutCubic)
        anim.setStartValue(start)
        anim.setEndValue(end)
        anim.finished.connect(lambda: self._landed(fly, image))
        anim.start()
        self._fly = fly

    def _landed(self, fly: QLabel, image: QImage) -> None:
        fly.deleteLater()
        self._fly = None
        self.busy = False
        self._keep(image)

    def _keep(self, image: QImage) -> None:
        case = self.state.case
        n = len(case.procedure.sites)
        before = len(case.done_sites())
        try:
            self.state.add_shot(image)
        except (OSError, ValueError) as err:
            self.ctx.toast(str(err))
            return
        if self.stage.frozen:
            self.freeze.setChecked(False)
            self._toggle_freeze()
        if len(case.done_sites()) == n and before < n:
            self.ctx.toast(f"All {n} views caught")

    def refresh(self) -> None:
        case = self.state.case
        if case is None:
            return
        proc = case.procedure
        cur = self.state.current_site()
        done = case.done_sites()
        self.stage.patient = (case.name, case.number)
        info = self.ctx.source.info()
        self._shown_size = (info.width, info.height)
        self._show_source_text()
        self.stage.update()
        if isinstance(self.ctx.source, DemoScopeCamera):
            self.ctx.source.set_look(proc.sites[cur].look)
        self.count.setText(f"{len(done)} of {len(proc.sites)}")
        self.progress.set_fraction(len(done) / len(proc.sites))
        self.map.set_state(proc, done, cur)
        self.draft_note.setText(
            "" if proc.reviewed else "Draft map, awaiting a consultant’s check."
        )
        self.site_hint.setText(
            "Next photo adds another of" if cur in done else "Next photo is saved as"
        )
        self.site_name.setText(proc.sites[cur].name)
        self._fill_tray()

    def _fill_tray(self) -> None:
        """Show the newest photos, as many as there is room for."""
        case = self.state.case
        if case is None:
            return
        W.clear_layout(self.tray)
        fits = max(1, (self.tray_host.width() + 9) // 89) if self.tray_host.width() > 0 else 4
        self._tray_fits = fits
        for shot in reversed(case.shots[-fits:]):
            thumb = W.OctLabel(shot.image, 80)
            thumb.setToolTip(shot.name)
            self.tray.addWidget(thumb)
        self.tray.addStretch(1)

    def resizeEvent(self, event) -> None:  # noqa: N802 (Qt name)
        super().resizeEvent(event)
        QTimer.singleShot(0, self._refit_tray)

    def _refit_tray(self) -> None:
        width = self.tray_host.width()
        if width > 0 and max(1, (width + 9) // 89) != getattr(self, "_tray_fits", None):
            self._fill_tray()


class ReviewScreen(Screen):
    def __init__(self, ctx) -> None:
        super().__init__(ctx)
        self.tool = "arrow"
        root = hbox(self, 0, 18)
        left = panel()
        ll = vbox(left, (22, 20, 22, 18), 12)
        head = hbox(spacing=10)
        col = vbox()
        col.addWidget(label("Pick the best pictures", "h1", size=26, weight=700))
        col.addWidget(label("Tap the star to put one in the report.", "mut"))
        head.addLayout(col, 1)
        head.addWidget(button("Compare visits", "b", on_click=self.compare))
        head.addWidget(button("Import files", "b", "usb", self._ask_import))
        self.xray_menu = button("X-ray machine", "b", on_click=self._xray_menu)
        self.xray_menu.setToolTip("Pictures the X-ray machine sent, or an X-ray disc or folder")
        head.addWidget(self.xray_menu)
        self.comparison = None
        head.addWidget(button("Star one of each view", "b", on_click=self._star_each))
        ll.addLayout(head)
        self.player = None
        self.empty = QWidget()
        el = vbox(self.empty, 0, 14)
        el.addStretch(1)
        none = label("No pictures in this case yet.", size=20, weight=600)
        none.setAlignment(Qt.AlignmentFlag.AlignCenter)
        el.addWidget(none)
        el.addWidget(
            button("Open the camera", "p", on_click=lambda: self.ctx.go("capture")),
            0,
            Qt.AlignmentFlag.AlignCenter,
        )
        el.addStretch(1)
        ll.addWidget(self.empty, 1)
        self.grid_host = QWidget()
        self.grid = W.FlowLayout(self.grid_host, 14)
        self.grid_scroll = scroll(self.grid_host)
        ll.addWidget(self.grid_scroll, 1)
        self.videos_host = QWidget()
        self.videos = W.FlowLayout(self.videos_host, 8)
        ll.addWidget(self.videos_host)
        foot = hbox(spacing=12)
        self.chosen = label("", "strong")
        foot.addWidget(self.chosen, 1)
        foot.addWidget(
            button("Write the report", "p", "next", lambda: self.ctx.go("report"), icon_after=True)
        )
        ll.addLayout(foot)
        root.addWidget(left, 1)

        self.aside = panel()
        self.aside.setFixedWidth(480)
        al = vbox(self.aside, 20, 12)
        self.canvas = W.MarkCanvas()
        self.canvas.clicked_at.connect(self._place)
        al.addWidget(self.canvas)
        tools = hbox(spacing=8)
        self.arrow = button("Arrow", "chip", checkable=True, on_click=lambda: self._tool("arrow"))
        self.circle = button(
            "Circle", "chip", checkable=True, on_click=lambda: self._tool("circle")
        )
        self.bright = button("Brighten", "chip", checkable=True, on_click=self._bright)
        tools.addWidget(self.arrow)
        tools.addWidget(self.circle)
        tools.addWidget(self.bright)
        tools.addWidget(button("Undo mark", "chip", on_click=self._undo))
        tools.addStretch(1)
        al.addLayout(tools)
        al.addWidget(
            label(
                "Tap the picture to place a mark. The original is never changed.", "mut", wrap=True
            )
        )
        self.view = QLineEdit()
        self.note = text_area(2, "Shown in the report")
        al.addWidget(field("View", self.view))
        al.addWidget(field("Note under the picture", self.note))
        al.addWidget(button("Remove from case", "b", "bin", self._remove))
        al.addStretch(1)
        root.addWidget(self.aside)
        self.view.textChanged.connect(self._rename)
        self.note.textChanged.connect(self._renote)

    def selected(self):
        case = self.state.case
        if case is None or not case.shots:
            return None
        return (
            self.state.shot(self.state.selected_shot)
            or next((s for s in case.shots if s.marks), None)
            or case.shots[0]
        )

    def _tool(self, name: str) -> None:
        self.tool = name
        self.arrow.setChecked(name == "arrow")
        self.circle.setChecked(name == "circle")

    def _bright(self) -> None:
        self.canvas.bright = self.bright.isChecked()
        self.canvas.update()

    def _place(self, x: float, y: float) -> None:
        from catchscope.model import Mark

        shot = self.selected()
        if shot:
            shot.marks.append(Mark(self.tool, round(x), round(y)))
            self.state.case.signed = False
            self._show(shot)

    def _undo(self) -> None:
        shot = self.selected()
        if shot and shot.marks:
            shot.marks.pop()
            self._show(shot)

    def _rename(self, text: str) -> None:
        shot = self.selected()
        if shot:
            shot.name = text
            lbl = self._names.get(shot.id)
            if lbl:
                lbl.setText(text)

    def _renote(self) -> None:
        shot = self.selected()
        if shot:
            shot.note = self.note.toPlainText()

    def _remove(self) -> None:
        shot = self.selected()
        if shot:
            self.state.remove_shot(shot.id)
            self.ctx.toast("Picture removed from the case. The saved file is kept.")

    def compare(self) -> None:
        from catchscope.ui.compare import Comparison

        case = self.state.case
        others = self.state.other_visits(case)
        if not others:
            self.ctx.toast(
                f"No other visit is saved for hospital number {case.number}."
                if case.number.strip()
                else "This patient has no hospital number yet."
            )
            return
        self.comparison = Comparison(case, others, self)
        self.comparison.open()

    def _ask_import(self) -> None:
        kinds = " ".join(f"*{k}" for k in PICTURE_TYPES + VIDEO_TYPES)
        chosen, _ = QFileDialog.getOpenFileNames(
            self,
            "Choose pictures and videos to bring into this case",
            "",
            f"Media ({kinds});;X-ray files, DICOM (*.dcm *);;All files (*)",
        )
        if chosen:
            self.import_files([Path(c) for c in chosen])

    def _xray_menu(self) -> None:
        menu = QMenu(self)
        waiting = len(dicom_receive.waiting())
        sent = menu.addAction(f"Sent by the X-ray machine ({waiting} waiting)")
        disc = menu.addAction("X-ray disc or folder…")
        picked = menu.exec(self.xray_menu.mapToGlobal(self.xray_menu.rect().bottomLeft()))
        if picked is sent:
            self.ctx.take_waiting()
        elif picked is disc:
            folder = QFileDialog.getExistingDirectory(self, "Choose the X-ray disc or folder")
            if folder:
                self.import_disc(Path(folder))

    def import_disc(self, folder: Path) -> None:
        found = dicom.find_files(folder)
        if found:
            self.ctx.bring_dicom(found)
        else:
            self.ctx.toast("No X-ray (DICOM) files were found there.")

    def import_files(self, paths: list[Path]) -> None:
        # X-ray files carry a patient's name, so they go through the check of whose they are.
        xray = [
            p
            for p in paths
            if p.suffix.lower() not in PICTURE_TYPES + VIDEO_TYPES and dicom.is_dicom(p)
        ]
        if xray:
            self.ctx.bring_dicom(xray)
            paths = [p for p in paths if p not in xray]
            if not paths:
                return
        pictures, videos, left_out = self.state.import_files(paths)
        said = f"Brought in {pictures} picture{'s' * (pictures != 1)}"
        said += f" and {videos} video{'s' * (videos != 1)}."
        if left_out:
            said += f" Left out {len(left_out)} that could not be read: {', '.join(left_out[:3])}."
        self.ctx.toast(said)

    def play(self, clip, number: int) -> None:
        from catchscope.ui.player import Player

        if not clip.path.exists():
            self.ctx.toast("That video file is no longer on this computer.")
            return
        try:
            self.player = Player(self.ctx, clip, f"Video {number}", self)
        except ImportError as err:
            self.ctx.toast(f"Videos cannot be played on this computer: {err}")
            return
        self.player.open()

    def _star_each(self) -> None:
        if self.state.case:
            self.state.case.star_one_of_each()
            self.refresh()

    def _select(self, shot_id: str) -> None:
        self.state.selected_shot = shot_id
        self.refresh()

    def _toggle_star(self, shot) -> None:
        shot.star = not shot.star
        self.state.case.signed = False
        self.refresh()

    def _show(self, shot) -> None:
        self.canvas.image, self.canvas.marks = shot.image, shot.marks
        self.canvas.whole = self.state.case.procedure.xray
        self.canvas.update()

    def refresh(self) -> None:
        case = self.state.case
        if case is None:
            return
        has = bool(case.shots)
        W.clear_layout(self.videos)
        for number, clip in enumerate(case.clips, 1):
            chip = button(clip.title(number), "chip", "next")
            chip.clicked.connect(lambda _=False, c=clip, n=number: self.play(c, n))
            chip.setToolTip("Play this video")
            self.videos.addWidget(chip)
        self.videos_host.setVisible(bool(case.clips))
        self.empty.setVisible(not has)
        self.grid_scroll.setVisible(has)
        self.aside.setVisible(has)
        videos = len(case.clips)
        self.chosen.setText(
            f"{len(case.starred())} chosen for the report"
            + (f", {videos} video{'s' * (videos != 1)} kept" if videos else "")
        )
        self._tool(self.tool)
        W.clear_layout(self.grid)
        self._names: dict[str, QLabel] = {}
        sel = self.selected()
        t = T()
        for shot in case.shots:
            card = QPushButton()
            card.setProperty("kind", "card")
            card.setCheckable(True)
            card.setChecked(sel is not None and shot.id == sel.id)
            card.setCursor(Qt.CursorShape.PointingHandCursor)
            card.setFixedSize(172, 196)
            card.setAccessibleName(shot.name)
            cl = vbox(card, 8, 4)
            pic = W.OctLabel(shot.image, 152)
            name = label(shot.name, wrap=True, size=15, weight=600)
            name.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
            cl.addWidget(pic)
            cl.addWidget(name, 1)
            W.passthrough(pic, name)
            self._names[shot.id] = name
            card.clicked.connect(lambda _=False, i=shot.id: self._select(i))
            star = QPushButton(card)
            star.setCheckable(True)
            star.setChecked(shot.star)
            star.setGeometry(124, 4, 44, 44)
            star.setCursor(Qt.CursorShape.PointingHandCursor)
            star.setAccessibleName("Use in report")
            star.setToolTip("Use in report")
            star.setStyleSheet(
                f"border-radius:22px;background:{t.acc if shot.star else 'rgba(11,13,14,0.8)'};"
            )
            star.setIcon(
                art.icon_pixmap(
                    "star",
                    t.acci if shot.star else "#ffffff",
                    23,
                    1.8,
                    t.acci if shot.star else "none",
                )
            )
            star.setIconSize(star.size() * 0.52)
            star.clicked.connect(lambda _=False, s=shot: self._toggle_star(s))
            self.grid.addWidget(card)
        if sel:
            self._show(sel)
            set_text(self.view, sel.name)
            set_text(self.note, sel.note)


class ReportScreen(Screen):
    def __init__(self, ctx) -> None:
        super().__init__(ctx)
        self._built_for = None
        root = hbox(self, 0, 18)
        left = panel()
        ll = vbox(left, (24, 20, 24, 18), 8)
        head = hbox(spacing=10)
        col = vbox()
        col.addWidget(label("What did you see?", "h1", size=26, weight=700))
        col.addWidget(label("Tap to write. Change any words after.", "mut"))
        head.addLayout(col, 1)
        word = button("Edit in Word", "b", on_click=self._open_in_word)
        word.setToolTip("Save a copy of the report that Word or LibreOffice can edit")
        head.addWidget(word)
        self.all_normal = button("All normal", "b", on_click=self._all_normal)
        head.addWidget(self.all_normal)
        ll.addLayout(head)
        ll.addWidget(
            label(
                "The ready-made sentences are drafts, awaiting a consultant’s check.",
                "mut",
                wrap=True,
            )
        )
        self.voice = VoiceRecorder(self)
        self.voice.failed.connect(self._voice_failed)
        self._voice_clock = QTimer(self)
        self._voice_clock.setInterval(500)
        self._voice_clock.timeout.connect(self._show_voice_clock)
        self._voice_player = None
        self.voice_host = QWidget()
        self.voice_row = W.FlowLayout(self.voice_host, 8)
        ll.addWidget(self.voice_host)
        self.form_host = QWidget()
        self.form = vbox(self.form_host, (4, 8, 12, 8), 16)
        ll.addWidget(scroll(self.form_host), 1)
        foot = hbox(spacing=12)
        self.sign = button("Sign the report", "p", "pen", self._sign, min_height=54)
        self.amend = button("Amend", "b", on_click=self._amend, min_height=54)
        self.hand = button(
            "Hand over copies",
            "p",
            "next",
            lambda: self.ctx.go("share"),
            icon_after=True,
            min_height=54,
        )
        foot.addWidget(self.amend)
        foot.addWidget(self.sign, 1)
        foot.addWidget(self.hand, 1)
        ll.addLayout(foot)
        root.addWidget(left, 1)

        self.paper = QTextBrowser()
        self.paper.setObjectName("paper")
        self.paper.setAccessibleName("Report preview")
        self.paper.setFixedWidth(560)
        self.paper.document().setDocumentMargin(34)
        W.add_shadow(self.paper, 36, 14)
        root.addWidget(self.paper)

        self._later = QTimer(self)
        self._later.setSingleShot(True)
        self._later.setInterval(250)
        self._later.timeout.connect(self.update_preview)
        self.editors: dict[str, QPlainTextEdit] = {}
        self.chips: dict[tuple[str, str], QPushButton] = {}

    def _build_form(self, case) -> None:
        W.clear_layout(self.form)
        self.editors.clear()
        self.chips.clear()
        for group, options in case.procedure.groups:
            box = QWidget()
            bl = vbox(box, 0, 8)
            bl.addWidget(label(group, size=19, weight=700))
            chips = QWidget()
            fl = W.FlowLayout(chips, 8)
            for opt in options:
                chip = button(opt, "chip", checkable=True)
                chip.clicked.connect(lambda _=False, g=group, o=opt: self._tap(g, o))
                fl.addWidget(chip)
                self.chips[(group, opt)] = chip
            bl.addWidget(chips)
            ed = text_area(2, "Nothing written yet")
            ed.setAccessibleName(group)
            ed.textChanged.connect(lambda g=group, e=ed: self._typed(g, e))
            bl.addWidget(ed)
            self.editors[group] = ed
            self.form.addWidget(box)
        self.detail_edits: dict[str, QLineEdit] = {}
        if case.procedure.details:
            box = QWidget()
            grid = QGridLayout(box)
            grid.setContentsMargins(0, 0, 0, 0)
            grid.setHorizontalSpacing(16)
            grid.setVerticalSpacing(12)
            for i, (key, caption, example) in enumerate(case.procedure.details):
                ed = QLineEdit()
                ed.setPlaceholderText(example)
                ed.textChanged.connect(lambda v, k=key: self._typed_detail(k, v))
                grid.addWidget(field(caption, ed), i // 2, i % 2)
                self.detail_edits[key] = ed
            self.form.addWidget(label("Procedure record", size=19, weight=700))
            self.form.addWidget(box)
        self.conclusion = text_area(3, "Your conclusion, in your words")
        self.conclusion.textChanged.connect(self._typed_conclusion)
        cap = field("Conclusion and advice", self.conclusion)
        self.form.addWidget(cap)
        self.form.addStretch(1)
        self._built_for = (case.id, case.proc)

    def _tap(self, group: str, option: str) -> None:
        self.state.case.tap_finding(group, option)
        self.refresh()

    def _typed(self, group: str, editor: QPlainTextEdit) -> None:
        case = self.state.case
        case.texts[group] = editor.toPlainText()
        self._unsign()

    def _typed_detail(self, key: str, value: str) -> None:
        self.state.case.details[key] = value
        self._unsign()

    def _typed_conclusion(self) -> None:
        self.state.case.conclusion = self.conclusion.toPlainText()
        self._unsign()

    def _unsign(self) -> None:
        case = self.state.case
        if case.signed:
            case.signed = False
            self._buttons()
        self._later.start()

    # -- spoken notes
    def toggle_voice(self) -> None:
        if self.voice.recording:
            self.stop_voice()
            return
        case = self.state.case
        if not voice.microphones():
            self.ctx.toast("No microphone was found. Plug one in and try again.")
            return
        number = len(case.voice) + 1
        path = case.folder / f"spoken note {number:02d} {uuid.uuid4().hex[:6]}{voice.EXTENSION}"
        try:
            self.voice.start(path)
        except (OSError, RuntimeError, ImportError) as err:
            self.ctx.toast(f"The note could not be recorded: {err}")
            return
        self._voice_clock.start()
        self._show_voice_clock()

    def stop_voice(self) -> None:
        if not self.voice.recording:
            return
        path = self.voice.path
        seconds = self.voice.stop()
        self._voice_clock.stop()
        if path.exists() and path.stat().st_size > 0:
            note = self.state.add_voice(path, seconds)
            self.ctx.toast(f"Spoken note saved, {note.length}")
        else:
            self.ctx.toast("The spoken note could not be saved.")
            self._fill_voice()

    def _voice_failed(self, reason: str) -> None:
        self._voice_clock.stop()
        self._fill_voice()
        self.ctx.toast(f"The note stopped: {reason}")

    def _show_voice_clock(self) -> None:
        whole = int(self.voice.elapsed())
        self.voice_button.setText(f"Stop, {whole // 60}:{whole % 60:02d}")
        self.voice_button.setProperty("kind", "rec")
        self.voice_button.style().unpolish(self.voice_button)
        self.voice_button.style().polish(self.voice_button)

    def _fill_voice(self) -> None:
        W.clear_layout(self.voice_row)
        self.voice_button = button("Record a spoken note", "chip", on_click=self.toggle_voice)
        self.voice_button.setToolTip("Speak a note into the microphone. It is kept with the case")
        self.voice_row.addWidget(self.voice_button)
        case = self.state.case
        for number, note in enumerate(case.voice if case else [], 1):
            chip = button(f"Note {number}, {note.length}", "chip", "next")
            chip.setToolTip("Play this note")
            chip.clicked.connect(lambda _=False, n=note: self.play_voice(n))
            self.voice_row.addWidget(chip)
        if self.voice.recording:
            self._show_voice_clock()

    def play_voice(self, note) -> None:
        if not note.path.exists():
            self.ctx.toast("That note is no longer on this computer.")
            return
        try:
            from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
        except ImportError as err:
            self.ctx.toast(f"Sound cannot be played on this computer: {err}")
            return
        if self._voice_player is None:
            player = QMediaPlayer(self)
            player.setAudioOutput(QAudioOutput(self))
            self._voice_player = player
        self._voice_player.stop()
        self._voice_player.setSource(QUrl.fromLocalFile(str(note.path)))
        self._voice_player.play()

    def leave(self) -> None:
        self.stop_voice()
        if self._voice_player is not None:
            self._voice_player.stop()

    def word_copy(self) -> Path:
        """Write the editable copy and say where it is."""
        case = self.state.case
        folder = case.folder if not case.sample else Path(tempfile.mkdtemp(prefix="catchscope-"))
        return write_for_word(case, folder / "report for Word.odt")

    def _open_in_word(self) -> None:
        try:
            path = self.word_copy()
        except OSError as err:
            self.ctx.toast(str(err))
            return
        opened = QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
        self.ctx.toast(
            "Opened a copy for editing. Changes made there stay in that file, not in CatchScope."
            if opened
            else f"The copy is saved at {path}, but no program opened it."
        )

    def _all_normal(self) -> None:
        self.state.case.all_normal()
        self.refresh()

    def _sign(self) -> None:
        case = self.state.case
        if not case.report_lines():
            self.ctx.toast("Write what you saw before signing.")
            return
        self.state.sign()
        if not case.sample:
            try:
                write_pdf(case, case.folder / "report.pdf")
            except OSError as err:
                self.ctx.toast(str(err))
                return
        self.ctx.toast("Report signed")
        bar = self.paper.verticalScrollBar()
        bar.setValue(bar.maximum())

    def _amend(self) -> None:
        self.state.amend()

    def _buttons(self) -> None:
        signed = self.state.case.signed
        self.sign.setVisible(not signed)
        self.amend.setVisible(signed)
        self.hand.setVisible(signed)

    def update_preview(self) -> None:
        case = self.state.case
        if case is None:
            return
        bar = self.paper.verticalScrollBar()
        at = bar.value()
        doc = build_document(case)
        doc.setDocumentMargin(34)
        self.paper.setDocument(doc)
        bar.setValue(at)

    def refresh(self) -> None:
        case = self.state.case
        if case is None:
            return
        if self._built_for != (case.id, case.proc):
            self._build_form(case)
        for (group, opt), chip in self.chips.items():
            chip.setChecked(opt in case.finds.get(group, []))
        for group, ed in self.editors.items():
            set_text(ed, case.texts.get(group, ""))
        for key, ed in self.detail_edits.items():
            set_text(ed, case.details.get(key, ""))
        set_text(self.conclusion, case.conclusion)
        self.all_normal.setVisible(any("Normal" in opts for _, opts in case.procedure.groups))
        self._fill_voice()
        self._buttons()
        self.update_preview()


DESTS = {
    "folder": (
        "Pen drive or folder",
        "You choose where when you copy",
        "usb",
        "Copy to pen drive or folder",
        True,
    ),
    "disc": ("CD or DVD", "Not built yet", "disc", "Burn the disc", False),
    "print": ("Printer", "Report on A4", "print", "Print the report", True),
    "hms": ("Hospital system", "Not built yet", "hosp", "Send to hospital system", False),
}


class ShareScreen(Screen):
    def __init__(self, ctx) -> None:
        super().__init__(ctx)
        self.dest = "folder"
        self.progress = -1.0
        self.result = ""
        self._steps: list = []
        self._total = 0
        root = hbox(self, 0, 18)
        left = panel()
        ll = vbox(left, (26, 24, 26, 24), 20)
        ll.addWidget(label("Where should the copy go?", "h1"))
        grid = QGridLayout()
        grid.setSpacing(14)
        self.cards: dict[str, QPushButton] = {}
        for i, (key, (name, detail, icon, _action, _works)) in enumerate(DESTS.items()):
            b = QPushButton()
            b.setProperty("kind", "card")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setMinimumHeight(96)
            b.setAccessibleName(f"{name}. {detail}")
            bl = hbox(b, (20, 18, 20, 18), 16)
            badge = QLabel()
            badge.setFixedSize(58, 58)
            badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            badge.setProperty("_dest_icon", icon)
            col = QWidget()
            cl = vbox(col)
            cl.addWidget(label(name, size=19, weight=700))
            cl.addWidget(label(detail, "mut"))
            bl.addWidget(badge)
            bl.addWidget(col, 1)
            W.passthrough(badge, col)
            b.clicked.connect(lambda _=False, k=key: self._pick(k))
            self.cards[key] = b
            grid.addWidget(b, i // 2, i % 2)
        ll.addLayout(grid)
        ll.addWidget(label("What goes on it", "h2"))
        self.items = vbox(spacing=0)
        self.switches: dict[str, W.Switch] = {}
        self.details: dict[str, QLabel] = {}
        for key, name in (
            ("report", "Report"),
            ("pictures", "Pictures"),
            ("videos", "Videos"),
            ("viewer", "Viewer"),
        ):
            row = hbox((2, 11, 2, 11), 14) if False else hbox(spacing=14)
            row.setContentsMargins(2, 11, 2, 11)
            col = vbox()
            col.addWidget(label(name, "strong"))
            self.details[key] = label("", "mut")
            col.addWidget(self.details[key])
            row.addLayout(col, 1)
            sw = W.Switch(name)
            sw.setChecked(True)
            sw.set_pos(1.0)
            sw.toggled.connect(self._reset)
            self.switches[key] = sw
            row.addWidget(sw)
            self.items.addLayout(row)
        ll.addLayout(self.items)
        ll.addStretch(1)
        root.addWidget(left, 1)

        aside = panel()
        aside.setFixedWidth(430)
        al = vbox(aside, 26, 14)
        self.ring = W.Ring()
        al.addWidget(self.ring, 1)
        self.title = label("", size=24, weight=700, wrap=True)
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.sub = label("", "mut", wrap=True)
        self.sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        al.addWidget(self.title)
        al.addWidget(self.sub)
        self.go = button("", "p", on_click=self._go, min_height=60)
        al.addWidget(self.go)
        root.addWidget(aside)

    def include(self) -> Include:
        s = self.switches
        return Include(
            report=s["report"].isChecked(),
            pictures=s["pictures"].isChecked(),
            videos=s["videos"].isChecked(),
            viewer=s["viewer"].isChecked(),
        )

    def _pick(self, key: str) -> None:
        self.dest = key
        self._reset()

    def _reset(self, *_a) -> None:
        self._steps = []
        self.progress = -1.0
        self.result = ""
        self.refresh()

    def _go(self) -> None:
        if self.progress >= 100:
            self._reset()
            self.ctx.go("today")
        elif self.dest == "folder":
            chosen = QFileDialog.getExistingDirectory(self, "Choose the pen drive or folder")
            if chosen:
                self.export_to(Path(chosen))
        elif self.dest == "print":
            self._print()

    def _print(self) -> None:
        from PySide6.QtPrintSupport import QPrintDialog, QPrinter

        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        if QPrintDialog(printer, self).exec():
            build_document(self.state.case).print_(printer)
            self.progress, self.result = 100.0, "Sent to the printer."
            self.refresh()

    def export_to(self, dest: Path) -> None:
        """Copy the case to ``dest``, one file at a time, checking each."""
        try:
            target, steps = plan_export(self.state.case, dest, self.include())
        except (OSError, ValueError) as err:
            self.ctx.toast(str(err))
            return
        self._steps, self._total, self._target = steps, len(steps), target
        self.progress = 0.0
        self.refresh()
        if W.ANIMATE:
            QTimer.singleShot(60, self._next_step)
        else:
            while self._steps:
                self._next_step()

    def _next_step(self) -> None:
        if not self._steps:
            return
        _name, work = self._steps.pop(0)
        try:
            work()
        except OSError as err:
            self._steps = []
            self.progress = -1.0
            self.refresh()
            self.ctx.toast(f"The copy stopped: {err}")
            return
        self.progress = 100.0 * (self._total - len(self._steps)) / self._total
        if not self._steps:
            self.result = f"Copied to “{self._target.name}”."
        self.refresh()
        if self._steps and W.ANIMATE:
            QTimer.singleShot(60, self._next_step)

    def refresh(self) -> None:
        case = self.state.case
        if case is None:
            return
        t = T()
        name, _detail, icon, action, works = DESTS[self.dest]
        for key, b in self.cards.items():
            b.setChecked(key == self.dest)
            badge = b.findChild(QLabel)
            badge.setPixmap(art.icon_pixmap(badge.property("_dest_icon"), t.acci, 30))
            badge.setStyleSheet(f"background:{t.acc};border-radius:16px;")
        spoken = len(case.voice)
        self.details["report"].setText(
            "PDF, "
            + ("signed" if case.signed else "draft")
            + (f", with {spoken} spoken note{'s' * (spoken != 1)}" if spoken else "")
        )
        self.details["pictures"].setText(f"{len(case.shots)} in this case")
        videos = len(case.clips)
        self.details["videos"].setText(f"{videos} in this case" if videos else "None in this case")
        self.switches["videos"].setEnabled(videos > 0)
        self.details["viewer"].setText("Opens on any computer, nothing to install")
        done = self.progress >= 100
        running = 0 <= self.progress < 100
        self.ring.set(max(0.0, self.progress), icon, done)
        if not works:
            self.title.setText(name)
            self.sub.setText(
                "This is not built yet. Use a pen drive, a folder or the printer for now."
            )
        elif done:
            self.title.setText(self.result)
            self.sub.setText(
                "Each file was checked against the original." if self.dest == "folder" else ""
            )
        elif running:
            self.title.setText(f"{round(self.progress)}%")
            self.sub.setText("Keep it plugged in.")
        else:
            self.title.setText(name)
            self.sub.setText(
                "Ready when you are."
                if case.signed
                else "The report is not signed yet. It will be marked as a draft."
            )
        self.go.setText("Back to today’s list" if done else "Working" if running else action)
        self.go.setEnabled(works and not running)
