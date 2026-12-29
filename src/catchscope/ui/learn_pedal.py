"""Learn a foot pedal: press it once, then say what it should do."""

from __future__ import annotations

from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtWidgets import QDialog, QPushButton

from catchscope import pedal
from catchscope.ui.widgets import button, hbox, label, vbox

QUIET_MS = 12000


class LearnPedal(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Learn a foot pedal")
        self.setObjectName("root")
        self.setMinimumWidth(480)
        self.learned: pedal.Pedal | None = None
        lay = vbox(self, 26, 12)
        self.title = label("Press the foot pedal once", "h1", wrap=True)
        self.words = label("CatchScope is waiting for it.", "mut", wrap=True)
        lay.addWidget(self.title)
        lay.addWidget(self.words)
        row = hbox(spacing=10)
        self.choices: dict[str, QPushButton] = {}
        for action, text in pedal.ACTIONS.items():
            kind = "p" if action == pedal.PHOTO else "b"
            b = button(text, kind, on_click=lambda _=False, a=action: self._choose(a))
            b.hide()
            self.choices[action] = b
            row.addWidget(b)
        row.addStretch(1)
        self.cancel = button("Cancel", "b", on_click=self.reject)
        row.addWidget(self.cancel)
        lay.addLayout(row)
        # No button takes the keyboard, so a pedal that sends Space or Enter cannot press one.
        for b in (*self.choices.values(), self.cancel):
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.setAutoDefault(False)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._quiet = QTimer(self)
        self._quiet.setSingleShot(True)
        self._quiet.setInterval(QUIET_MS)
        self._quiet.timeout.connect(self._nothing_came)
        self._quiet.start()

    def event(self, event) -> bool:
        # Taken here, before Qt uses Tab to move around or Enter to press a button.
        if event.type() == QEvent.Type.ShortcutOverride:
            event.accept()
            return True
        if event.type() == QEvent.Type.KeyPress:
            if event.key() == Qt.Key.Key_Escape:
                self.reject()
            elif not event.isAutoRepeat():
                self._heard(pedal.from_key(event))
            return True
        if (
            event.type() == QEvent.Type.MouseButtonPress
            and event.button().value in pedal.MOUSE_NAMES
        ):
            self._heard(pedal.Pedal(event.button().value, pedal.MOUSE))
            return True
        return super().event(event)

    def _heard(self, found: pedal.Pedal | None) -> None:
        self._quiet.stop()
        if found is None or not found.name:
            self.words.setText(
                "This pedal only holds down a key such as Ctrl or Shift, which cannot be used "
                "by itself. Its own set-up program may let it send another key, such as F5."
            )
            return
        self.learned = found
        self.title.setText(f"This pedal sends {found.name}")
        self.words.setText("What should it do? If this is not your pedal, press the pedal now.")
        for b in self.choices.values():
            b.show()

    def _nothing_came(self) -> None:
        self.words.setText(
            "Nothing has arrived yet. Check that the pedal is plugged in and that this window is "
            "in front. Pedals that are neither a keyboard nor a mouse are not supported yet."
        )

    def _choose(self, action: str) -> None:
        self.learned.action = action
        self.accept()
