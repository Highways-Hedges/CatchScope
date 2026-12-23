from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer
from PySide6.QtGui import QCloseEvent, QResizeEvent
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

from catchscope import APP_NAME, INTENDED_USE, __version__, art
from catchscope.capture.demo_scope import DemoScopeCamera
from catchscope.capture.source import FrameSource
from catchscope.model import AppState
from catchscope.theme import THEMES, ThemeManager, style_sheet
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
        self.source_id = "demo"
        self.screen_name = ""

        self.root = QWidget()
        self.root.setObjectName("root")
        self.setCentralWidget(self.root)
        outer = hbox(self.root)

        # -- the rail
        rail = QWidget()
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
        ml = vbox(main, (22, 18, 22, 22), 16)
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

        self.themes.changed.connect(self._theme_changed)
        self.state.changed.connect(self._state_changed)
        self.apply_theme()
        self.go("today", animate=False)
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
            self.toast("A name and a hospital number are needed before the camera opens.")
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
    def use_source(self, source_id: str) -> None:
        """Switch between the demo picture and a real camera or capture card."""
        if source_id == self.source_id:
            return
        capturing = self.screen_name == "capture"
        if capturing:
            self.screens["capture"].leave()
        try:
            if source_id == "demo":
                new: FrameSource = DemoScopeCamera(parent=self)
            else:
                from catchscope.capture.system_camera import SystemCamera

                new = SystemCamera(source_id, parent=self)
        except Exception as err:
            self.toast(f"That video source could not be opened: {err}")
            if capturing:
                self.screens["capture"].enter()
            return
        self.source.deleteLater()
        self.source, self.source_id = new, source_id
        self.toast(f"Video source: {new.info().name}")
        if capturing:
            self.screens["capture"].enter()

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

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 (Qt name)
        if self.screen_name:
            self.screens[self.screen_name].leave()
        self.save_now()
        self.source.stop()
        super().closeEvent(event)
