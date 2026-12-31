from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer
from PySide6.QtGui import QCloseEvent, QMouseEvent, QResizeEvent
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QGraphicsOpacityEffect,
    QGridLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QToolButton,
    QWidget,
)

from catchscope import APP_NAME, INTENDED_USE, __version__, art, dicom, dicom_receive
from catchscope.capture import system_camera
from catchscope.capture.demo_scope import DemoScopeCamera
from catchscope.capture.source import FrameSource
from catchscope.model import AppState
from catchscope.theme import THEMES, ThemeManager, settings, style_sheet
from catchscope.ui import widgets as W
from catchscope.ui.screens_case import (
    CaptureScreen,
    PatientScreen,
    ReportScreen,
    ReviewScreen,
    ShareScreen,
)
from catchscope.ui.screens_home import LibraryScreen, SettingsScreen, TodayScreen
from catchscope.ui.widgets import button, hbox, label, panel, vbox

CASE_STEPS = (
    ("patient", "Patient", "who"),
    ("capture", "Capture", "cam"),
    ("review", "Pick", "star"),
    ("report", "Report", "pen"),
    ("share", "Hand over", "out"),
)
NAV = (
    ("today", "Today", "home"),
    ("case", "Case", "cam"),
    ("library", "Library", "lib"),
    ("settings", "Settings", "cog"),
)


class MainWindow(QMainWindow):
    def __init__(
        self,
        source: FrameSource | None = None,
        state: AppState | None = None,
        themes: ThemeManager | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} {__version__}")
        self.resize(1440, 900)
        self.setMinimumSize(1100, 700)
        self.themes = themes or ThemeManager(self)
        W.bind_themes(self.themes)
        self.state = state or AppState(self)
        self.source: FrameSource = source or DemoScopeCamera(parent=self)
        self.source_id = "demo" if source is None else "custom"
        # The card the user chose, as (id, name), kept even while it is unplugged.
        self.wanted_source: tuple[str, str] | None = None
        self.screen_name = ""

        self.root = QWidget()
        self.root.setObjectName("root")
        self.setCentralWidget(self.root)
        outer = hbox(self.root)

        # -- the rail
        rail = self.rail = QWidget()
        rail.setObjectName("rail")
        rail.setFixedWidth(96)
        rl = vbox(rail, (12, 18, 12, 16), 8)
        self.logo = QLabel()
        self.logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.logo.setAccessibleName(APP_NAME)
        rl.addWidget(self.logo)
        rl.addSpacing(14)
        self.nav: dict[str, QToolButton] = {}
        group = QButtonGroup(self)
        for key, text, icon in NAV:
            b = self._nav_button(text, icon)
            b.clicked.connect(lambda _=False, k=key: self.go(k))
            group.addButton(b)
            self.nav[key] = b
            rl.addWidget(b)
        rl.addStretch(1)
        self.themes_button = self._nav_button("Themes", "pal")
        self.themes_button.clicked.connect(self.toggle_palette)
        rl.addWidget(self.themes_button)
        about = self._nav_button("About", "who")
        about.setCheckable(False)
        about.clicked.connect(self.show_about)
        self.about_button = about
        about.hide()  # About lives in Settings › About once that exists; kept for the keyboard
        outer.addWidget(rail)

        # -- the main area
        main = QWidget()
        ml = self._main_layout = vbox(main, (22, 18, 22, 22), 16)
        self.full_video = False
        self.header = panel()
        hl = hbox(self.header, (18, 10, 12, 10), 12)
        self.avatar = label("", "avatar")
        self.avatar.setFixedSize(44, 44)
        self.avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hl.addWidget(self.avatar)
        col = vbox()
        self.title = label("", size=18, weight=700)
        self.subtitle = label("", "mut")
        col.addWidget(self.title)
        col.addWidget(self.subtitle)
        hl.addLayout(col, 1)
        self.steps: dict[str, QPushButton] = {}
        for key, text, icon in CASE_STEPS:
            b = button(text, "step", icon, checkable=True)
            b.clicked.connect(lambda _=False, k=key: self.go(k))
            self.steps[key] = b
            hl.addWidget(b)
        ml.addWidget(self.header)
        self.stack = QStackedWidget()
        ml.addWidget(self.stack, 1)
        outer.addWidget(main, 1)

        self.screens = {
            "today": TodayScreen(self),
            "patient": PatientScreen(self),
            "capture": CaptureScreen(self),
            "review": ReviewScreen(self),
            "report": ReportScreen(self),
            "share": ShareScreen(self),
            "library": LibraryScreen(self),
            "settings": SettingsScreen(self),
        }
        for s in self.screens.values():
            self.stack.addWidget(s)
        self.preview = self.screens["capture"].stage  # the live picture

        # -- things that float over the window
        self.palette_box = panel("pop")
        self.palette_box.setParent(self.root)
        grid = QGridLayout(self.palette_box)
        grid.setContentsMargins(16, 16, 16, 16)
        grid.setSpacing(10)
        self.palette_cards: dict[str, W.ThemeCard] = {}
        for i, key in enumerate(THEMES):
            card = W.ThemeCard(key, compact=True)
            card.clicked.connect(lambda _=False, k=key: self.themes.choose(k))
            self.palette_cards[key] = card
            grid.addWidget(card, i // 3, i % 3)
        self.palette_box.resize(326, 222)
        self.palette_box.hide()

        self.toast_label = label("", "toast")
        self.toast_label.setParent(self.root)
        self.toast_label.setAccessibleDescription("Status message")
        self.toast_label.hide()
        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.timeout.connect(self.toast_label.hide)
        self._fade: QLabel | None = None

        # Typed words are written to disk within two seconds, without anyone pressing Save.
        self._autosave = QTimer(self)
        self._autosave.setInterval(2000)
        self._autosave.timeout.connect(self.save_now)
        self._autosave.start()
        self._told_problem = ""

        # Pictures an X-ray machine sends over the network. Off unless switched on in Settings.
        self.receiver = dicom_receive.Receiver(self)
        self.receiver.arrived.connect(self._dicom_arrived)
        self.receive_problem = ""
        self._arrivals: list[Path] = []
        self._bringing = False
        self._arrival_timer = QTimer(self)
        self._arrival_timer.setSingleShot(True)
        self._arrival_timer.setInterval(400)
        self._arrival_timer.timeout.connect(self._file_arrivals)
        self.ask_other_patient = self._ask_other_patient
        if self.receive_settings()[0]:
            self.receive_problem = self.set_receiving(*self.receive_settings())

        self.themes.changed.connect(self._theme_changed)
        self.state.changed.connect(self._state_changed)
        self.apply_theme()
        self.go("today", animate=False)
        if source is None:
            self._restore_source()
        if self.state.unread:
            self.toast(
                f"{len(self.state.unread)} saved case folder(s) could not be read. "
                "Nothing was deleted."
            )

    # ------------------------------------------------------------ building
    def _nav_button(self, text: str, icon: str) -> QToolButton:
        b = QToolButton()
        b.setProperty("kind", "nav")
        b.setText(text)
        b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        b.setCheckable(True)
        b.setFixedSize(72, 62)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        W.set_icon(b, icon, "rink", "prii")
        return b

    # ------------------------------------------------------------- moving
    def go(self, name: str, animate: bool = True) -> None:
        case = self.state.case
        if name == "case":
            if case is None:
                self.toast("Choose a patient from today’s list first.")
                name = "today"
            else:
                name = "capture" if case.ready else "patient"
        if name in self.steps and case is None:
            self.toast("Choose a patient from today’s list first.")
            name = "today"
        if name == "capture" and case is not None and not case.ready:
            self.toast(case.needed)
            name = "patient"
        if name == self.screen_name:
            self._sync_chrome()
            return
        shot = self.root.grab() if (animate and W.ANIMATE and self.isVisible()) else None
        if self.screen_name:
            self.screens[self.screen_name].leave()
        self.save_now()
        self.screen_name = name
        self.palette_box.hide()
        self.themes_button.setChecked(False)
        screen = self.screens[name]
        screen.refresh()
        self.stack.setCurrentWidget(screen)
        self._sync_chrome()
        screen.enter()
        if name in ("capture", "review"):
            self.take_waiting(quiet=True)
        if shot is not None:
            self._crossfade(shot)

    def _sync_chrome(self) -> None:
        in_case = self.screen_name in self.steps
        self.header.setVisible(in_case)
        for key, b in self.nav.items():
            b.setChecked(key == self.screen_name or (key == "case" and in_case))
        for key, b in self.steps.items():
            b.setChecked(key == self.screen_name)
        self.refresh_header()

    def refresh_header(self) -> None:
        case = self.state.case
        if case is None:
            return
        self.avatar.setText(case.initials)
        self.title.setText(case.name or "New patient")
        self.subtitle.setText(
            ", ".join(x for x in (case.age_sex, case.number, case.procedure.name) if x)
        )

    def _state_changed(self) -> None:
        if self.screen_name:
            self.screens[self.screen_name].refresh()
        self.refresh_header()

    def set_full_video(self, on: bool) -> None:
        """Give the whole screen to the live picture, or bring everything back."""
        if on == self.full_video or (on and self.screen_name != "capture"):
            return
        self.full_video = on
        self.rail.setVisible(not on)
        self.header.setVisible(not on and self.screen_name in self.steps)
        self._main_layout.setContentsMargins(*((0, 0, 0, 0) if on else (22, 18, 22, 22)))
        self.palette_box.hide()
        self.screens["capture"].show_full(on)
        if on:
            self._was_maximized = self.isMaximized()
            self.showFullScreen()
            self.toast("Esc leaves full size. Space takes a photo, R records.")
        elif self.isFullScreen():
            self.showMaximized() if self._was_maximized else self.showNormal()

    # -------------------------------------------------------------- themes
    def apply_theme(self) -> None:
        t = self.themes.t
        QApplication.instance().setStyleSheet(style_sheet(t))
        self.logo.setPixmap(art.logo_pixmap(t))
        W.refresh_icons(self)
        W.restyle_shadows(self)
        for key, card in self.palette_cards.items():
            card.setChecked(key == self.themes.chosen)
        if self.screen_name:
            self.screens[self.screen_name].refresh()
        self.update()

    def _theme_changed(self) -> None:
        shot = self.root.grab() if (W.ANIMATE and self.isVisible()) else None
        self.apply_theme()
        if shot is not None:
            self._crossfade(shot, 350)

    def _crossfade(self, pixmap, ms: int = 260) -> None:
        """Lay a picture of the old screen over the new one and fade it away."""
        if self._fade is not None:
            self._fade.deleteLater()
        cover = QLabel(self.root)
        cover.setPixmap(pixmap)
        cover.setGeometry(self.root.rect())
        cover.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        fx = QGraphicsOpacityEffect(cover)
        cover.setGraphicsEffect(fx)
        cover.show()
        cover.raise_()
        self.palette_box.raise_()
        anim = QPropertyAnimation(fx, b"opacity", cover)
        anim.setDuration(ms)
        anim.setStartValue(1.0)
        anim.setEndValue(0.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.finished.connect(lambda c=cover: self._fade_done(c))
        anim.start()
        self._fade = cover

    def _fade_done(self, cover: QLabel) -> None:
        if self._fade is cover:
            self._fade = None
        cover.deleteLater()

    def toggle_palette(self) -> None:
        show = not self.palette_box.isVisible()
        self.palette_box.setVisible(show)
        self.themes_button.setChecked(show)
        if show:
            self._place_floaters()
            self.palette_box.raise_()
        self._sync_chrome()

    # --------------------------------------------------------------- video
    def _restore_source(self) -> None:
        """Go back to the card chosen last time, and keep watching for cards."""
        store = settings()
        saved = str(store.value("source/id", "demo"))
        if saved != "demo":
            self.wanted_source = (saved, str(store.value("source/name", "Capture card")))
            if not self._open_wanted(quiet=True):
                self.toast(
                    f"{self.wanted_source[1]} is not connected, so the demo picture is shown. "
                    "It is used again as soon as it is plugged in."
                )
        w = system_camera.watcher()
        if w is not None:
            w.videoInputsChanged.connect(self.cameras_changed)

    def _find_wanted(self) -> str | None:
        """The id the wanted card has now. Ids change with the USB port, so the name counts too."""
        if self.wanted_source is None:
            return None
        listed = system_camera.list_cameras()
        wanted_id, wanted_name = self.wanted_source
        if any(cid == wanted_id for cid, _ in listed):
            return wanted_id
        return next((cid for cid, name in listed if name == wanted_name), None)

    def _open_wanted(self, quiet: bool = False) -> bool:
        found = self._find_wanted()
        if found is None:
            return False
        return self._switch(found, quiet)

    def cameras_changed(self) -> None:
        """A card was plugged in, unplugged, or freed. Runs by itself and from "Look again"."""
        if self.wanted_source is not None:
            found = self._find_wanted()
            if found is not None and self.source_id == "demo":
                if self._switch(found, quiet=True):
                    self.toast(f"{self.wanted_source[1]} is connected and in use.")
            elif found is None and self.source_id != "demo":
                self.toast(f"{self.wanted_source[1]} was unplugged.")
        if self.screen_name == "settings":
            self.screens["settings"].refresh()

    def use_source(self, source_id: str) -> None:
        """The user picks the demo picture or a real camera or capture card."""
        if source_id == self.source_id:
            return
        system_camera.forget_failures()
        if source_id == "demo":
            self.wanted_source = None
            settings().setValue("source/id", "demo")
            self._switch("demo")
            return
        name = dict(system_camera.list_cameras()).get(source_id)
        if name is None:
            self.toast("That capture card is not connected.")
            return
        if self._switch(source_id):
            self.wanted_source = (source_id, name)
            store = settings()
            store.setValue("source/id", source_id)
            store.setValue("source/name", name)

    def _switch(self, source_id: str, quiet: bool = False) -> bool:
        capturing = self.screen_name == "capture"
        if capturing:
            self.screens["capture"].leave()
        try:
            if source_id == "demo":
                new: FrameSource = DemoScopeCamera(parent=self)
            else:
                new = system_camera.open_camera(source_id, self)
        except Exception as err:
            if not quiet:
                self.toast(f"That video source could not be opened: {err}")
            if capturing:
                self.screens["capture"].enter()
            return False
        self.source.stop()
        self.source.deleteLater()
        self.source, self.source_id = new, source_id
        if not quiet:
            self.toast(f"Video source: {new.info().name}")
        if capturing:
            self.screens["capture"].enter()
        elif self.screen_name:
            self.screens[self.screen_name].refresh()
        return True

    def reopen_source(self) -> bool:
        """Open the current card afresh, after it dropped out or was busy. True if it opened."""
        if self.source_id in ("demo", "custom"):
            return False
        found = self._find_wanted() if self.wanted_source else self.source_id
        if found is None:
            return False
        return self._switch(found, quiet=True)

    def set_source(self, source: FrameSource) -> None:
        capturing = self.screen_name == "capture"
        if capturing:
            self.screens["capture"].leave()
        self.source.stop()
        self.source, self.source_id = source, "custom"
        if capturing:
            self.screens["capture"].enter()

    # ------------------------------------------------------------ messages
    def toast(self, text: str) -> None:
        self.toast_label.setText(text)
        self.toast_label.adjustSize()
        self.toast_label.show()
        self.toast_label.raise_()
        self._place_floaters()
        self._toast_timer.start(2600)

    # ------------------------------------------------- X-ray machine (DICOM)
    def receive_settings(self) -> tuple[bool, int, str, str]:
        """(on, port, this computer's name, the only machine allowed or "")."""
        s = settings()
        try:
            port = int(s.value("dicom/port", dicom_receive.DEFAULT_PORT))
        except (TypeError, ValueError):
            port = dicom_receive.DEFAULT_PORT
        return (
            str(s.value("dicom/receive", "false")).lower() == "true",
            port,
            dicom_receive.tidy_title(str(s.value("dicom/title", dicom_receive.DEFAULT_TITLE))),
            str(s.value("dicom/only_from", "") or ""),
        )

    def set_receiving(self, on: bool, port: int, title: str, only_from: str = "") -> str:
        """Remember the choice and start or stop listening. Returns the problem, or ""."""
        s = settings()
        s.setValue("dicom/receive", "true" if on else "false")
        s.setValue("dicom/port", port)
        s.setValue("dicom/title", dicom_receive.tidy_title(title))
        s.setValue("dicom/only_from", only_from.strip())
        self.receiver.stop()
        self.receive_problem = ""
        if on:
            try:
                self.receiver.start(port, title, only_from)
            except (OSError, ImportError) as err:
                self.receive_problem = str(err)
        return self.receive_problem

    def _dicom_arrived(self, path: str) -> None:
        # A machine sends a whole run of files at once: wait for a pause, then file them together.
        self._arrivals.append(Path(path))
        self._arrival_timer.start()

    def _file_arrivals(self) -> None:
        if self._bringing:  # still writing the last lot; look again shortly
            self._arrival_timer.start()
            return
        paths, self._arrivals = self._arrivals, []
        case = self.state.case
        in_case = case is not None and self.screen_name in self.steps
        mine: list[Path] = []
        others: set[str] = set()
        for path in paths:
            try:
                info = dicom.read_info(path)
            except ValueError:
                others.add("a file that could not be read")
                continue
            if in_case and dicom.same_patient(case.number, info.patient_id):
                mine.append(path)
            else:
                others.add(info.who)
        if mine:
            self.bring_dicom(mine, waiting=True, checked=True)
        if others:
            self.toast(
                f"The X-ray machine sent pictures for {'; '.join(sorted(others))}. They are "
                "waiting: open that patient and they come in at the Pick step."
            )

    def take_waiting(self, quiet: bool = False) -> None:
        """File what is waiting from the X-ray machine under the open case.

        Pictures whose patient number matches the case come in at once. With
        ``quiet`` the others are left alone; otherwise the user is asked.
        """
        case = self.state.case
        if case is None or self._bringing:
            return
        paths = dicom_receive.waiting()
        if quiet:
            mine = []
            for path in paths:
                try:
                    if dicom.same_patient(case.number, dicom.read_info(path).patient_id):
                        mine.append(path)
                except ValueError:
                    pass
            if mine:
                self.bring_dicom(mine, waiting=True, checked=True)
            return
        if not paths:
            self.toast(
                "Nothing is waiting from the X-ray machine."
                if self.receiver.running
                else "Nothing is waiting. Receiving from the X-ray machine is off in Settings."
            )
            return
        self.bring_dicom(paths, waiting=True)

    def bring_dicom(self, paths: list[Path], waiting: bool = False, checked: bool = False) -> None:
        """Bring DICOM files into the open case, after checking whose they are.

        Files for another patient number are only added if the user says so.
        ``waiting`` files came over the network and are removed from the
        waiting folder once they are safely in the case.
        """
        case = self.state.case
        if case is None or self._bringing:
            return
        mine: list[Path] = []
        others: dict[str, list[Path]] = {}
        unread = 0
        for path in paths:
            try:
                info = dicom.read_info(path)
            except ValueError:
                unread += 1
                continue
            if checked or dicom.same_patient(case.number, info.patient_id):
                mine.append(path)
            else:
                others.setdefault(info.who, []).append(path)
        left = 0
        for who, theirs in others.items():
            answer = self.ask_other_patient(who, len(theirs), waiting)
            if answer == "add":
                mine += theirs
            elif answer == "delete" and waiting:
                for path in theirs:
                    path.unlink(missing_ok=True)
            else:
                left += len(theirs)
        pictures = videos = 0
        self._bringing = True  # making a video lets other events run; keep them from piling in
        try:
            for path in mine:
                try:
                    added = self.state.import_dicom(path)
                except (ValueError, OSError):
                    unread += 1
                    continue
                pictures += added[0]
                videos += added[1]
                if waiting:
                    path.unlink(missing_ok=True)
        finally:
            self._bringing = False
        said = f"From the X-ray machine: {pictures} picture{'s' * (pictures != 1)}"
        said += f" and {videos} video{'s' * (videos != 1)}."
        if left:
            said += f" {left} for another patient left {'waiting' if waiting else 'out'}."
        if unread:
            said += f" {unread} could not be read."
        self.toast(said)

    def _ask_other_patient(self, who: str, count: int, waiting: bool) -> str:
        """Ask before pictures named for someone else go into this case."""
        case = self.state.case
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle("These pictures name another patient")
        box.setText(
            f"{count} X-ray file{'s' * (count != 1)} carry the name and number: {who}.\n\n"
            f"The open case is {case.name}, {case.number}.\n\n"
            "Add them to this case only if you are sure they belong to this patient."
        )
        add = box.addButton("Add to this case", QMessageBox.ButtonRole.AcceptRole)
        leave = box.addButton(
            "Leave them waiting" if waiting else "Leave them out", QMessageBox.ButtonRole.RejectRole
        )
        delete = (
            box.addButton("Delete them", QMessageBox.ButtonRole.DestructiveRole)
            if waiting
            else None
        )
        box.setDefaultButton(leave)
        box.exec()
        if box.clickedButton() is add:
            return "add"
        return "delete" if delete is not None and box.clickedButton() is delete else "leave"

    def about_text(self) -> str:
        return (
            f"{APP_NAME} {__version__}\n\n{INTENDED_USE}\n\n"
            "Free software under the GNU General Public License, version 3 or later. "
            "It comes with no warranty. The hospital is responsible for checking it "
            "in its own setting before clinical use."
        )

    def show_about(self) -> None:
        QMessageBox.about(self, f"About {APP_NAME}", self.about_text())

    def _place_floaters(self) -> None:
        r = self.root.rect()
        self.palette_box.move(106, r.height() - self.palette_box.height() - 16)
        t = self.toast_label
        t.move((r.width() - t.width()) // 2, r.height() - t.height() - 26)
        if self._fade is not None:
            self._fade.setGeometry(r)

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 (Qt name)
        super().resizeEvent(event)
        self._place_floaters()

    def save_now(self) -> None:
        self.state.save()
        problem = self.state.save_problem
        if problem and problem != self._told_problem:
            self.toast(problem)
        self._told_problem = problem

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 (Qt name)
        # Buttons and pictures pass on the clicks they do not use, so a foot pedal that
        # acts as an extra mouse button ends up here.
        if self.screen_name == "capture" and self.screens["capture"].pedal_click(
            event.button().value
        ):
            event.accept()
            return
        super().mousePressEvent(event)

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 (Qt name)
        if self.screen_name:
            self.screens[self.screen_name].leave()
        self.save_now()
        self.source.stop()
        self.receiver.stop()
        super().closeEvent(event)
