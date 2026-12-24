# CatchScope

Open source video and image capture for endoscopy: bronchoscopy, gastroscopy,
colonoscopy and laparoscopy. It runs on Linux, Windows and macOS.

**Status: pre-alpha.** The redesigned interface is in place and can be tried
with a drawn demo picture. It is not ready for patients.

What works today:

- Six themes (Theatre is the default). The area around the live picture stays black in all of them.
- The five steps of a case: Patient, Capture, Pick, Report, Hand over.
- Photos, saved at once as lossless PNG files, and a view map that fills as you go.
- Video recording (button or the R key) to Matroska files with MPEG-4 video. A recording cut
  short by a crash still plays up to the last part written to disk. VLC plays these files.
- Picture tools on the capture screen: flip, grey, invert colours, zoom, a line of text, full-size
  video, and saved profiles. Photos and videos are saved as shown.
- Capture cards the system lists as a camera appear as soon as they are plugged in, are remembered,
  and reconnect by themselves.
- Videos play inside the app at quarter, half, normal or double speed, and any frame can be kept
  as a photo. Pictures and videos can be imported from a flash drive. The report can be opened
  in Word or LibreOffice as an editable copy.
- Report settings: hospital name, address, logo, a line at the foot, two to four pictures in a row,
  and whether pictures and the reason are shown.
- Compare visits: pictures and conclusions of two visits of the same patient (same hospital number)
  side by side.
- Spoken notes recorded with the microphone on the Report step, kept with the case and copied at
  hand-over. Untested with a real microphone so far.
- Second screen: a view-only copy of the live picture for another PC or TV on the same network,
  opened in a browser with an address that carries a fresh six-digit code. It is off unless
  switched on for a case and stops when you leave the capture step. The picture is not encrypted,
  so it is for the hospital's own network only and must never be opened to the internet.
- Cases are saved on the computer as you work, with no Save button, and come back at the next start.
- Arrows and circles on a copy of a picture, a report with tap-to-write findings, sign and amend, PDF.
- Copy to a pen drive or folder with a small viewer, and printing on A4.

What does not work yet:

- Capture cards beyond what the computer lists as a camera (that path is untested on real hardware).
- Logins, encryption of saved cases, CD or DVD burning, and the hospital system link.
- Sound in videos and H.264 video.
- Six patients on the list are samples. The organ maps and the ready-made report
  sentences are drafts awaiting a consultant's check.

## Intended use

CatchScope records, stores and reports the pictures an endoscope produces. It
is a documentation tool. It does not diagnose, does not measure for treatment
and does not control the endoscope. The live clinical picture must always come
from the endoscope's own monitor.

CatchScope comes with no warranty. A hospital that uses it is responsible for
checking it in its own setting. See [docs/intended-use.md](docs/intended-use.md).

## What it will do

- Live preview, still capture and crash-safe video recording from any common
  video output (HDMI, DVI, SDI, DisplayPort, VGA, component, S-Video,
  composite, USB, network streams) through most capture cards.
- Patient and consultant details, with a worklist from a hospital management
  system or typed in by hand.
- Structured reports per procedure with chosen images, signed and saved as PDF.
- Export of a self-contained patient copy to CD, DVD or pen drive.
- A link to a hospital management system: patients in, reports and key images
  out. Works alone when there is no link.

The order of work is in [docs/roadmap.md](docs/roadmap.md).

## Run it from source

You need Python 3.11 or later.

```
python -m venv .venv
.venv/bin/pip install -e ".[dev]"        # Windows: .venv\Scripts\pip
.venv/bin/catchscope
```

On Linux, Qt needs a few system libraries:
`sudo apt install libegl1 libgl1 libxkbcommon0 libfontconfig1 libdbus-1-3 libva2 libva-drm2 libpulse0 libxrandr2 libxrender1`.

## Test it

```
.venv/bin/ruff check .
.venv/bin/pytest
```

Tests use a virtual camera (`catchscope.capture.VirtualCamera`), so no capture
hardware or screen is needed.

## Licence

GNU General Public License, version 3 or later. See [LICENSE](LICENSE).
Contributions are welcome: read [CONTRIBUTING.md](CONTRIBUTING.md) first.
