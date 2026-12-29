"""Foot pedals, and what each one does.

Most USB foot pedals act as a small keyboard: a press sends one key, often F5.
A few act as an extra mouse button. CatchScope learns whatever a pedal sends
and ties it to an action, so no pedal has to be listed here by name.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass

from PySide6.QtCore import QKeyCombination, Qt
from PySide6.QtGui import QKeyEvent, QKeySequence

from catchscope.theme import settings

PHOTO, VIDEO = "photo", "video"
ACTIONS = {PHOTO: "Take a photo", VIDEO: "Start or stop the video"}

KEY, MOUSE = "key", "mouse"
# Left and right clicks work the screen itself, so a pedal cannot use them.
MOUSE_NAMES = {
    Qt.MouseButton.MiddleButton.value: "Middle mouse button",
    Qt.MouseButton.BackButton.value: "Back mouse button",
    Qt.MouseButton.ForwardButton.value: "Forward mouse button",
}
_HELD = {
    Qt.Key.Key_Control,
    Qt.Key.Key_Shift,
    Qt.Key.Key_Alt,
    Qt.Key.Key_AltGr,
    Qt.Key.Key_Meta,
    Qt.Key.Key_CapsLock,
    Qt.Key.Key_unknown,
}
_KEYPAD = Qt.KeyboardModifier.KeypadModifier


@dataclass
class Pedal:
    code: int
    kind: str = KEY
    action: str = PHOTO

    @property
    def name(self) -> str:
        if self.kind == MOUSE:
            return MOUSE_NAMES.get(self.code, "Mouse button")
        return self.keys.toString(QKeySequence.SequenceFormat.NativeText)

    @property
    def keys(self) -> QKeySequence:
        return QKeySequence(self.code)

    def same_signal(self, other: Pedal) -> bool:
        return (self.kind, self.code) == (other.kind, other.code)

    @classmethod
    def from_dict(cls, d: object) -> Pedal | None:
        """A saved pedal, or None when the saved words make no sense."""
        if not isinstance(d, dict):
            return None
        code, kind, action = d.get("code"), d.get("kind"), d.get("action")
        if type(code) is not int or code <= 0 or action not in ACTIONS:
            return None
        if kind == KEY or (kind == MOUSE and code in MOUSE_NAMES):
            pedal = cls(code, kind, action)
            return pedal if pedal.name else None
        return None


def default_pedals() -> list[Pedal]:
    return [Pedal(Qt.Key.Key_F5.value)]


def from_key(event: QKeyEvent) -> Pedal | None:
    """What a key press from a pedal is, or None for a key that is only held, like Ctrl."""
    key = event.key()
    if key in _HELD or key <= 0:
        return None
    mods = event.modifiers() & ~_KEYPAD
    return Pedal(QKeyCombination(mods, Qt.Key(key)).toCombined())


def load_pedals() -> list[Pedal]:
    raw = settings().value("pedal/list", None)
    if raw is None:
        return default_pedals()
    try:
        saved = json.loads(str(raw))
    except ValueError:
        return default_pedals()
    if not isinstance(saved, list):
        return default_pedals()
    return [p for p in map(Pedal.from_dict, saved) if p is not None]


def save_pedals(pedals: list[Pedal]) -> None:
    settings().setValue("pedal/list", json.dumps([asdict(p) for p in pedals]))


def assign(new: Pedal) -> list[Pedal]:
    """Remember a pedal. One that sends the same thing is replaced, not listed twice."""
    pedals = load_pedals()
    for i, old in enumerate(pedals):
        if old.same_signal(new):
            pedals[i] = new
            break
    else:
        pedals.append(new)
    save_pedals(pedals)
    return pedals


def forget(gone: Pedal) -> list[Pedal]:
    pedals = [p for p in load_pedals() if not p.same_signal(gone)]
    save_pedals(pedals)
    return pedals
