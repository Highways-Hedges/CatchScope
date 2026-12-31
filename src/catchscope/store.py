"""Keep cases on disk, so nothing is lost when the app closes.

Each case has one folder. ``case.json`` in it holds everything typed and
chosen; the pictures and videos sit beside it as ordinary files.
"""

from __future__ import annotations

import json
import os
from datetime import date, datetime
from pathlib import Path

from PySide6.QtGui import QImage

from catchscope.model import Case, Clip, Mark, Shot, data_dir
from catchscope.organs import PROCEDURES

FILE = "case.json"
VERSION = 1


def case_to_dict(case: Case) -> dict:
    return {
        "version": VERSION,
        "id": case.id,
        "day": case.day.isoformat(),
        "when": case.when,
        "name": case.name,
        "age_sex": case.age_sex,
        "number": case.number,
        "proc": case.proc,
        "consultant": case.consultant,
        "referred_by": case.referred_by,
        "reason": case.reason,
        "finds": case.finds,
        "texts": case.texts,
        "details": {
            key: case.details[key] for key, _, _ in case.procedure.details if case.details.get(key)
        },
        "conclusion": case.conclusion,
        "signed": case.signed,
        "signed_at": case.signed_at.isoformat() if case.signed_at else None,
        "started": case.started,
        "shots": [
            {
                "id": s.id,
                "site": s.site,
                "name": s.name,
                "file": s.path.name,
                "star": s.star,
                "note": s.note,
                "marks": [[m.kind, m.x, m.y] for m in s.marks],
            }
            for s in case.shots
            if s.path is not None
        ],
        "clips": [{"id": c.id, "file": c.path.name, "seconds": c.seconds} for c in case.clips],
        "voice": [{"id": c.id, "file": c.path.name, "seconds": c.seconds} for c in case.voice],
    }


def case_text(case: Case) -> str:
    return json.dumps(case_to_dict(case), indent=1, ensure_ascii=False)


def has_content(case: Case) -> bool:
    return bool(case.name.strip() or case.number.strip() or case.shots or case.clips or case.voice)


def save_case(case: Case, text: str | None = None) -> None:
    """Write the case file. The old file stays whole until the new one is complete."""
    folder = case.folder
    folder.mkdir(parents=True, exist_ok=True)
    tmp = folder / (FILE + ".part")
    with tmp.open("w", encoding="utf-8") as f:
        f.write(text if text is not None else case_text(case))
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, folder / FILE)


def case_from_dict(d: dict, folder: Path) -> Case:
    proc = d.get("proc", "egd")
    if proc not in PROCEDURES:
        raise ValueError(f"unknown procedure {proc!r}")
    case = Case(
        id=str(d["id"]),
        day=date.fromisoformat(d["day"]),
        when=d.get("when", ""),
        name=d.get("name", ""),
        age_sex=d.get("age_sex", ""),
        number=d.get("number", ""),
        proc=proc,
        consultant=d.get("consultant", ""),
        referred_by=d.get("referred_by", ""),
        reason=d.get("reason", ""),
        finds={k: list(v) for k, v in d.get("finds", {}).items()},
        texts=dict(d.get("texts", {})),
        conclusion=d.get("conclusion", ""),
        signed=bool(d.get("signed")),
        signed_at=datetime.fromisoformat(d["signed_at"]) if d.get("signed_at") else None,
        started=bool(d.get("started")),
    )
    known = {key for key, _, _ in case.procedure.details}
    case.details = {k: str(v) for k, v in d.get("details", {}).items() if k in known}
    sites = len(case.procedure.sites)
    for s in d.get("shots", []):
        path = folder / Path(s["file"]).name
        image = QImage(str(path))
        if image.isNull():  # the file was moved or damaged; leave it out, keep the rest
            continue
        case.shots.append(
            Shot(
                id=str(s["id"]),
                site=min(max(int(s.get("site", 0)), -1), sites - 1),
                image=image,
                name=s.get("name", ""),
                path=path,
                star=bool(s.get("star")),
                note=s.get("note", ""),
                marks=[Mark(k, int(x), int(y)) for k, x, y in s.get("marks", [])],
            )
        )
    for c in d.get("clips", []):
        path = folder / Path(c["file"]).name
        if path.exists():
            case.clips.append(Clip(id=str(c["id"]), path=path, seconds=float(c.get("seconds", 0))))
    for c in d.get("voice", []):
        path = folder / Path(c["file"]).name
        if path.exists():
            case.voice.append(Clip(id=str(c["id"]), path=path, seconds=float(c.get("seconds", 0))))
    return case


def load_cases() -> tuple[list[Case], list[str]]:
    """Read every saved case. Returns the cases and the folders that could not be read."""
    root = data_dir() / "cases"
    cases: list[Case] = []
    unread: list[str] = []
    if not root.is_dir():
        return cases, unread
    for file in sorted(root.glob(f"*/{FILE}")):
        try:
            case = case_from_dict(json.loads(file.read_text(encoding="utf-8")), file.parent)
            # The folder on disk is the truth, even if it was renamed by hand.
            case.kept_in = file.parent
            cases.append(case)
        except (OSError, ValueError, KeyError, TypeError):
            unread.append(file.parent.name)
    return cases, unread
