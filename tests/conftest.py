import os

import pytest

# Tests never need a real screen.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(autouse=True)
def clean_home(tmp_path, monkeypatch):
    """Keep every test away from the real settings and the real case folder."""
    from PySide6.QtCore import QSettings

    from catchscope.ui import widgets

    monkeypatch.setenv("CATCHSCOPE_DATA", str(tmp_path / "data"))
    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(
        QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(tmp_path / "settings")
    )
    monkeypatch.setattr(widgets, "ANIMATE", False)
    yield
