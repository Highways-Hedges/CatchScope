# CatchScope

Open source video and image capture for endoscopy (bronchoscopy, gastroscopy,
colonoscopy and laparoscopy) and for X-ray rooms: angiograms in the cath lab and
the C-arm in orthopaedic theatre. It runs on Linux, Windows and macOS.

**Status: pre-alpha.** The redesigned interface is in place and can be tried
with a drawn demo picture. It is not ready for patients.

What works today:

- Six themes (Theatre is the default). The area around the live picture stays black in all of them.
- The five steps of a case: Patient, Capture, Pick, Report, Hand over.
- Three rooms on the Patient step: Endoscopy, Cath lab (coronary, leg, brain and other
  angiograms) and Orthopaedic theatre (C-arm surgery). The X-ray rooms take the picture from the
  machine's video output through the same capture card. X-ray pictures are shown and printed
  whole, never cut to the endoscope shape, and the report has lines for the access site,
  contrast, screening time, radiation dose and implants, typed in by the doctor.
- DICOM from X-ray machines. Switch on "Receive from the X-ray machine" in Settings and the
  machine can send pictures over the hospital network; DICOM files, discs and folders can be
  brought in on the Pick step. A single picture becomes a photo, a run becomes a video, and a
  dose report fills the dose and screening time on the report. Pictures go into the open case
  only when the patient number matches; anything else waits and is added only if someone says so.
  The machine's own files are kept untouched with the case and copied at hand-over. Receiving is
  off by default, has no password and no encryption, and is for the hospital's own network only.
- Photos, saved at once as lossless PNG files, and a view map that fills as you go.
- Video recording (button or the R key) to Matroska files with MPEG-4 video. A recording cut
  short by a crash still plays up to the last part written to disk. VLC plays these files.
- Picture tools on the capture screen: flip, grey, invert colours, zoom, a line of text, full-size
  video, and saved profiles. Photos and videos are saved as shown.
- Capture cards the system lists as a camera appear as soon as they are plugged in, are remembered,
  and reconnect by themselves.
- Foot pedals that act as a USB keyboard or an extra mouse button. F5 takes a photo from the start.
  Settings can learn any other pedal and set each one to take a photo or start and stop the video.
- A hospital number format chosen in Settings: digits only, letters then digits, or as Gilead Health
  writes them, with the number of digits set by the hospital. New patients are checked against it.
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
- The X-ray rooms and DICOM have been tried with made-up test pictures only, not on a real
  angiography machine or C-arm. Sending pictures on to a hospital picture archive (PACS) and
  asking a machine for its worklist are not built. Pictures made from DICOM are 8-bit copies
  for the record; the kept DICOM file is the original.
- Eight patients on the list are samples. The organ and vessel maps and the ready-made report
  sentences are drafts awaiting a consultant's check.

## Intended use

CatchScope records, stores and reports the pictures an endoscope, an
angiography machine or a C-arm produces. It is a documentation tool. It does
not diagnose, does not measure for treatment and does not control the endoscope
or the X-ray machine. The live clinical picture must always come from the
machine's own monitor.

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

## Build it from source

You need Python 3.11 or later (64-bit) and about 2 GB of free disk space. Every
command is typed in the CatchScope folder, the one that holds this README.

### Windows 10 or 11

**1. Install Python.** Download the 64-bit Windows installer from
[python.org/downloads](https://www.python.org/downloads/windows/). If the installer
offers "Add python.exe to PATH", tick it. Then open PowerShell (Start menu, type
`powershell`) and check it:

```powershell
py --version
```

It should print 3.11 or later. If `py` is not found, try `python --version`, and
use `python` in place of `py` in step 3.

**2. Get the source.** Either download
[the ZIP file](https://github.com/Highways-Hedges/CatchScope/archive/refs/heads/main.zip),
right-click it, choose Extract All, and open PowerShell in the extracted folder that
holds `README.md` and `pyproject.toml`. Or, with [Git](https://git-scm.com/download/win):

```powershell
cd $HOME
git clone https://github.com/Highways-Hedges/CatchScope.git
cd CatchScope
```

**3. Set up the build tools.** This makes a private Python folder called `.venv`, so
nothing else on the computer changes. The second command downloads several hundred
megabytes.

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
```

**4. Try it before building** (optional):

```powershell
.venv\Scripts\python -m catchscope
```

**5. Build the app.** Close CatchScope first if it is running.

```powershell
.venv\Scripts\python packaging\build.py
```

It takes a few minutes. The result is `dist\CatchScope\CatchScope.exe`.

**6. Install it.** Copy the whole `dist\CatchScope` folder, not only the `.exe`, to
where you want it, for example `C:\CatchScope`. Right-click `CatchScope.exe` to pin it
or make a shortcut. The computer that runs it does not need Python.

**To update later,** get the new source and build again. With Git:

```powershell
git pull
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python packaging\build.py
```

With a ZIP file, extract the new one to a new folder and repeat steps 3 to 6. Your cases
and settings are kept elsewhere, in your Windows user folder, so replacing the app does
not touch them.

**If something goes wrong**

| What you see | What to do |
| --- | --- |
| `py` or `python` is not recognised, or the Microsoft Store opens | Install Python from python.org, then open a new PowerShell window |
| `No matching distribution found for PySide6` | Python is 32-bit, or too new for PySide6. Install a 64-bit Python 3.13 or 3.14, delete `.venv`, and repeat step 3 |
| `Access is denied` or `PermissionError` while building | CatchScope is still running from `dist`. Close it and build again |
| "Windows protected your PC" when starting it | The app is not signed. Choose More info, then Run anyway |
| The app does not start on another computer | The whole `CatchScope` folder was not copied |
| No picture from the capture card | Close other capture software, then Settings, Video source, Look again |

### Linux

These are for Debian and Ubuntu:

```bash
sudo apt install git python3-venv binutils libegl1 libgl1 libxkbcommon0 libfontconfig1 \
  libdbus-1-3 libva2 libva-drm2 libpulse0 libxrandr2 libxrender1
git clone https://github.com/Highways-Hedges/CatchScope.git
cd CatchScope
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
.venv/bin/python -m catchscope          # try it
.venv/bin/python packaging/build.py     # build it
```

The result is `dist/CatchScope/CatchScope`. Keep the whole folder together. It runs on
systems as new as, or newer than, the one it was built on.

### macOS

Install Python from [python.org/downloads](https://www.python.org/downloads/macos/), then in Terminal:

```bash
git clone https://github.com/Highways-Hedges/CatchScope.git
cd CatchScope
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
.venv/bin/python -m catchscope          # try it
.venv/bin/python packaging/build.py     # build it
```

The result is `dist/CatchScope.app`. Use with a camera on macOS is untested.

Each system builds only its own version: build on Windows for Windows, and so on.

## Test it

On Windows, use `.venv\Scripts\` in place of `.venv/bin/`.

```
.venv/bin/ruff check .
.venv/bin/pytest
```

Tests use a virtual camera (`catchscope.capture.VirtualCamera`), so no capture
hardware or screen is needed.

## Licence

GNU General Public License, version 3 or later. See [LICENSE](LICENSE).
Contributions are welcome: read [CONTRIBUTING.md](CONTRIBUTING.md) first.
