# Contributing to CatchScope

Thank you for helping. CatchScope will be used beside patients, so a few rules
are stricter than in most projects.

## Rules that are never broken

1. **No real patient data, ever.** Not in code, tests, issues, screenshots,
   sample videos or commit messages. Use invented names and numbers. Endoscopy
   footage must be published teaching material whose licence allows reuse, or
   footage you have written consent to share, with all patient text removed.
2. **Stay inside the intended use.** CatchScope documents; it does not
   diagnose, measure for treatment or control a device. A feature that crosses
   that line needs a discussion in an issue first. See
   [docs/intended-use.md](docs/intended-use.md).
3. **Never lose a recording.** A change to capture or storage needs a test
   that shows what happens on signal loss, a full disk and a sudden stop.

## How to make a change

1. Open an issue that says what you want to change and why, unless it is a
   small fix.
2. Write the test first, watch it fail, then write the code.
3. Run `ruff check .` and `pytest`. Both must pass on Linux, Windows and
   macOS; the automated build checks all three.
4. If your change adds or changes a way a patient could be harmed, update
   [docs/risks.md](docs/risks.md) in the same pull request.
5. Keep pull requests small and say in plain words what the user will notice.

## Code style

- Python 3.11 or later, formatted and checked by ruff (settings in
  `pyproject.toml`).
- Words on screen are plain English, with no jargon, and say what the user can
  do next.
- Every capture backend implements `catchscope.capture.FrameSource`. Screens
  never talk to a device directly.

## Licence of contributions

By contributing you agree that your work is released under the GNU General
Public License, version 3 or later.

## Security problems

Do not open a public issue. See [SECURITY.md](SECURITY.md).
