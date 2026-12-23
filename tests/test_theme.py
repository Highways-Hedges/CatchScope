import pytest

from catchscope.theme import THEMES, ThemeManager, contrast, style_sheet


def test_six_themes_and_theatre_is_the_default():
    assert list(THEMES) == ["theatre", "daylight", "marigold", "deodar", "rosewater", "reef"]
    assert ThemeManager().chosen == "theatre"


@pytest.mark.parametrize("key", list(THEMES))
def test_every_theme_is_readable(key):
    t = THEMES[key]
    assert contrast(t.ink, t.panel) >= 7
    assert contrast(t.ink, t.bg) >= 7
    assert contrast(t.mut, t.panel) >= 4.5
    assert contrast(t.prii, t.pri) >= 4.5
    assert contrast(t.acci, t.acc) >= 4.5
    assert contrast(t.rink, t.rail) >= 4.5
    assert t.pri in style_sheet(t)


def test_the_chosen_theme_is_remembered():
    ThemeManager().choose("reef")
    assert ThemeManager().chosen == "reef"


def test_an_unknown_theme_is_refused():
    themes = ThemeManager()
    with pytest.raises(ValueError):
        themes.choose("nonsense")
    assert themes.chosen == "theatre"


def test_dimming_shows_theatre_only_while_the_camera_is_on():
    themes = ThemeManager()
    themes.choose("daylight")
    themes.set_dim_while_capturing(True)
    assert themes.shown == "daylight"
    themes.set_capturing(True)
    assert themes.shown == "theatre"
    assert themes.chosen == "daylight"
    themes.set_capturing(False)
    assert themes.shown == "daylight"
