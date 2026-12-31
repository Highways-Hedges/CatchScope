"""Hand over a copy: one folder that opens on any computer, nothing to install."""

from __future__ import annotations

import hashlib
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from html import escape
from pathlib import Path

from catchscope.model import Case, safe_name
from catchscope.report import marked_image, write_pdf


@dataclass
class Include:
    report: bool = True
    pictures: bool = True
    videos: bool = True
    viewer: bool = True


def _digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def folder_name(case: Case) -> str:
    return safe_name(f"{case.name} {case.number} {case.day.isoformat()}")


def viewer_html(
    case: Case,
    pictures: list[tuple[str, str]],
    has_report: bool,
    videos: list[tuple[str, str]] = (),
) -> str:
    e = escape
    films = "".join(
        f'<p><a class="b" href="videos/{e(f)}">Video {i}, {e(length)}</a></p>'
        for i, (f, length) in enumerate(videos, 1)
    )
    if films:
        films += "<p>If a video does not open, use the free VLC player.</p>"
    figs = "".join(
        f'<figure><a href="pictures/{e(f)}"><img src="pictures/{e(f)}" alt=""></a>'
        f"<figcaption>{e(c)}</figcaption></figure>"
        for f, c in pictures
    )
    report = '<p><a class="b" href="report.pdf">Open the report (PDF)</a></p>' if has_report else ""
    draft = "" if case.signed else "<p><b>Draft: this report is not signed.</b></p>"
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(case.name)}, {e(case.procedure.name)}</title>
<style>body{{font-family:system-ui,sans-serif;margin:0;background:#0f1c22;color:#edf5f5}}
main{{max-width:1100px;margin:auto;padding:28px}}h1{{margin:0 0 4px}}p{{color:#a5bcc0}}
.b{{display:inline-block;background:#5fd4c4;color:#05241f;padding:12px 20px;border-radius:14px;
font-weight:700;text-decoration:none}}.g{{display:grid;gap:14px;
grid-template-columns:repeat(auto-fill,minmax(220px,1fr))}}figure{{margin:0;background:#182a31;
border-radius:16px;padding:10px}}img{{width:100%;border-radius:10px;display:block}}
figcaption{{padding:8px 4px 2px}}</style><main>
<h1>{e(case.name)}</h1><p>{e(case.age_sex)}, {e(case.number)}. {e(case.procedure.name)},
{case.day:%d %b %Y}. {e(case.consultant)}</p>{draft}{report}{films}<div class="g">{figs}</div>
<p>Made with CatchScope. Keep this copy private: it holds a patient's medical pictures.</p>
</main></html>"""


def plan_export(
    case: Case, dest: Path, include: Include
) -> tuple[Path, list[tuple[str, Callable[[], None]]]]:
    """Work out the steps of an export. Each step writes and then checks one file.

    Returns the folder that will be made and the steps, so the screen can show
    true progress. Nothing is written until a step is called.
    """
    if not dest.is_dir():
        raise NotADirectoryError(f"{dest} is not a folder")
    clips = [c for c in case.clips if c.path.exists()] if include.videos else []
    spoken = [c for c in case.voice if c.path.exists()] if include.report else []
    if not (include.report or include.pictures or clips):
        raise ValueError("Nothing is switched on to copy")
    target = dest / folder_name(case)
    n = 2
    while target.exists():
        target = dest / f"{folder_name(case)} ({n})"
        n += 1
    steps: list[tuple[str, Callable[[], None]]] = []
    listed: list[tuple[str, str]] = []

    films: list[tuple[str, str]] = []

    def make_folder() -> None:
        target.mkdir(parents=True)
        if include.pictures:
            (target / "pictures").mkdir()
        if clips:
            (target / "videos").mkdir()
        if spoken:
            (target / "spoken notes").mkdir()

    steps.append(("Making the folder", make_folder))
    if include.report:
        steps.append(("Report", lambda: write_pdf(case, target / "report.pdf") and None))
    if include.pictures:
        for i, shot in enumerate(case.shots, 1):
            name = f"{i:03d} {safe_name(shot.name)}.png"
            listed.append((name, shot.caption))

            def copy(shot=shot, name=name) -> None:
                out = target / "pictures" / name
                if shot.path and shot.path.exists() and not shot.marks:
                    shutil.copyfile(shot.path, out)
                    if _digest(out) != _digest(shot.path):
                        raise OSError(f"{name} did not copy correctly")
                else:  # sample pictures, or pictures with marks drawn on a copy
                    image = (
                        marked_image(
                            shot, shot.image.width(), octagon=False, whole=case.procedure.xray
                        )
                        if shot.marks
                        else shot.image
                    )
                    if not image.save(str(out), "PNG"):
                        raise OSError(f"{name} could not be written")

            steps.append((shot.name, copy))
    for i, clip in enumerate(clips, 1):
        name = f"video {i:02d}{clip.path.suffix}"
        films.append((name, clip.length))

        def copy_film(clip=clip, name=name) -> None:
            out = target / "videos" / name
            shutil.copyfile(clip.path, out)
            if _digest(out) != _digest(clip.path):
                raise OSError(f"{name} did not copy correctly")

        steps.append((f"Video {i}", copy_film))
    for i, note in enumerate(spoken, 1):
        name = f"spoken note {i:02d}{note.path.suffix}"

        def copy_note(note=note, name=name) -> None:
            out = target / "spoken notes" / name
            shutil.copyfile(note.path, out)
            if _digest(out) != _digest(note.path):
                raise OSError(f"{name} did not copy correctly")

        steps.append((f"Spoken note {i}", copy_note))
    # The X-ray machine's own files go along with the pictures and videos made from them,
    # so the next hospital can open them in its own X-ray viewer.
    originals = sorted((case.folder / "dicom").glob("*.dcm")) if not case.sample else []
    if originals and (include.pictures or include.videos):

        def copy_originals() -> None:
            out_dir = target / "dicom"
            out_dir.mkdir()
            for source in originals:
                out = out_dir / source.name
                shutil.copyfile(source, out)
                if _digest(out) != _digest(source):
                    raise OSError(f"{source.name} did not copy correctly")

        steps.append((f"X-ray originals ({len(originals)})", copy_originals))
    if include.viewer:

        def write_viewer() -> None:
            (target / "index.html").write_text(
                viewer_html(case, listed, include.report, films), encoding="utf-8"
            )

        steps.append(("Viewer", write_viewer))
    return target, steps
