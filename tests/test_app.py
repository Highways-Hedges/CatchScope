import os
import subprocess
import sys

import pytest

import catchscope
from catchscope.app import build_parser, main


def test_version_is_set():
    assert catchscope.__version__.count(".") == 2


def test_intended_use_says_documentation_only():
    text = catchscope.INTENDED_USE
    assert "documentation tool" in text
    assert "does not diagnose" in text


def test_version_flag_prints_name_and_version(capsys):
    with pytest.raises(SystemExit) as stop:
        build_parser().parse_args(["--version"])
    assert stop.value.code == 0
    assert capsys.readouterr().out.strip() == f"CatchScope {catchscope.__version__}"


def test_negative_quit_time_is_refused(capsys):
    assert main(["--quit-after-ms", "-5"]) == 2
    assert "must not be negative" in capsys.readouterr().err


def test_app_opens_and_closes_by_itself():
    # In its own process, as a user would start it, so that quitting the app
    # does not disturb the other tests.
    done = subprocess.run(
        [sys.executable, "-m", "catchscope", "--quit-after-ms", "300"],
        env={**os.environ, "QT_QPA_PLATFORM": "offscreen"},
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
