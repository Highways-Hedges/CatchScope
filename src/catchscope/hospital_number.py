"""The shape a hospital number must have, chosen by each hospital."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass

from catchscope.theme import settings

ANY, DIGITS, LETTERS, GILEAD = "any", "digits", "letters", "gilead"
KINDS = {
    ANY: "Anything",
    DIGITS: "Digits only",
    LETTERS: "Letters, then digits",
    GILEAD: "Gilead Health",
}
# What each kind starts with when it is chosen: 123456, AB12345 and MRD-00001.
STARTS = {DIGITS: (0, 6), LETTERS: (2, 5), GILEAD: (0, 5)}
MAX_DIGITS, MAX_LETTERS = 12, 6
_WORDS = "no one two three four five six seven eight nine ten eleven twelve".split()


def _count(n: int, thing: str) -> str:
    return f"{_WORDS[n]} {thing}{'s' * (n != 1)}"


@dataclass
class NumberFormat:
    kind: str = ANY
    letters: int = 2
    digits: int = 6
    prefix: str = "MRD"  # Gilead Health puts these before the dash; MRD is its own default

    @classmethod
    def from_dict(cls, d: object) -> NumberFormat:
        out = cls()
        if not isinstance(d, dict):
            return out
        if d.get("kind") in KINDS:
            out.kind = d["kind"]
        for attr, most in (("letters", MAX_LETTERS), ("digits", MAX_DIGITS)):
            value = d.get(attr)
            if type(value) is int and 1 <= value <= most:
                setattr(out, attr, value)
        if isinstance(d.get("prefix"), str):
            out.prefix = clean_prefix(d["prefix"])
        return out

    @property
    def example(self) -> str:
        run = ("1234567890" * 2)[: self.digits]
        if self.kind == DIGITS:
            return run
        if self.kind == LETTERS:
            return "ABCDEF"[: self.letters] + run
        if self.kind == GILEAD:
            return f"{self.prefix or 'MRD'}-{'1'.zfill(self.digits)}"
        return ""

    @property
    def rule(self) -> str:
        """The rule in words, or an empty string when anything is allowed."""
        digits = _count(self.digits, "digit")
        if self.kind == DIGITS:
            return f"{digits}, like {self.example}"
        if self.kind == LETTERS:
            return f"{_count(self.letters, 'letter')}, then {digits}, like {self.example}"
        if self.kind == GILEAD:
            return f"{self.prefix or 'MRD'}, a dash, then {digits}, like {self.example}"
        return ""

    def fits(self, number: str) -> bool:
        number = number.strip()
        if self.kind == DIGITS:
            pattern = rf"[0-9]{{{self.digits}}}"
        elif self.kind == LETTERS:
            pattern = rf"[A-Z]{{{self.letters}}}[0-9]{{{self.digits}}}"
        elif self.kind == GILEAD:
            pattern = rf"{re.escape(self.prefix or 'MRD')}-[0-9]{{{self.digits}}}"
        else:
            return bool(number)
        return re.fullmatch(pattern, number) is not None

    def tidy(self, number: str) -> str:
        """Fix only what cannot change whose number it is: spaces, capitals, and the
        fixed beginning and leading zeros of a Gilead number. Digits are never dropped."""
        number = number.strip()
        if self.kind == ANY:
            return number
        number = re.sub(r"\s+", "", number)
        if self.kind == DIGITS:
            return number
        number = number.upper()
        if self.kind == GILEAD:
            prefix = self.prefix or "MRD"
            found = re.fullmatch(rf"(?:{re.escape(prefix)}-?)?([0-9]+)", number)
            if found and len(found[1]) <= self.digits:
                return f"{prefix}-{found[1].zfill(self.digits)}"
        return number


def clean_prefix(text: str) -> str:
    """Gilead Health keeps only capital letters and digits here."""
    return re.sub(r"[^A-Z0-9]", "", text.upper())[:8]


def load_format() -> NumberFormat:
    try:
        return NumberFormat.from_dict(
            json.loads(str(settings().value("number/format", "") or "{}"))
        )
    except ValueError:
        return NumberFormat()


def save_format(fmt: NumberFormat) -> None:
    settings().setValue("number/format", json.dumps(asdict(fmt)))
