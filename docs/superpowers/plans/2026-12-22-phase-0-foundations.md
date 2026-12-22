# Phase 0 Foundations Implementation Plan

**Goal:** An empty CatchScope app that installs and starts on Linux, Windows and macOS from an automated build.

**Architecture:** Python package `catchscope` under `src/`. Every capture backend implements `catchscope.capture.FrameSource`; phase 0 ships one, `VirtualCamera`, which draws a repeatable test picture so tests need no hardware. The main window shows frames from whichever source it is given.

**Tech Stack:** Python 3.11+, PySide6 (Qt 6), pytest with pytest-qt, ruff, PyInstaller, GitHub Actions.

**Spec:** the "Endoscopy capture software plan" document (roadmap row "0. Foundations"); summary in `docs/roadmap.md`.

## Global Constraints

- Licence GPL-3.0-or-later.
- No real patient data anywhere in the repository.
- Intended-use statement appears in README, `docs/intended-use.md` and Help › About, word for word from `catchscope.INTENDED_USE`.
- Tests run with no screen (`QT_QPA_PLATFORM=offscreen`) and no capture hardware.

## Review Focus

- Signal loss while previewing: picture is cleared and the reason shown (test_signal_loss_clears_the_picture_and_says_why).
- Empty frame from a source: ignored, last good picture kept (test_empty_frame_is_ignored).
- Changing source while one runs: old one stopped and disconnected (test_changing_source_stops_the_old_one).
- Tiny or odd picture sizes: still render (test_tiny_picture_still_renders); zero size refused (test_source_info_refuses_bad_sizes).
- Bad command-line value: refused with a plain message (test_negative_quit_time_is_refused).

## Tasks

- [x] Task 1: project files (`pyproject.toml`, `LICENSE`, `README.md`, `CONTRIBUTING.md`, `SECURITY.md`, `docs/intended-use.md`, `docs/risks.md`, `docs/roadmap.md`).
- [x] Task 2: `FrameSource`, `SourceInfo` (`src/catchscope/capture/source.py`) and `VirtualCamera` (`virtual_camera.py`), tests in `tests/test_virtual_camera.py`.
- [x] Task 3: `PreviewWidget`, `MainWindow` (`src/catchscope/ui/`), `main()` with `--version` and `--quit-after-ms` (`src/catchscope/app.py`), tests in `tests/test_main_window.py` and `tests/test_app.py`.
- [x] Task 4: `packaging/build.py` (PyInstaller) and `.github/workflows/ci.yml` (style check, tests, build, start the built app, keep it as a download) on ubuntu-22.04, windows-latest and macos-latest.
- [ ] Task 5: push and confirm the three builds pass on GitHub.
