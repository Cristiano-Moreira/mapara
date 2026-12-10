"""Tests for 1.0.0rc11, from the independent audit of November 2026: the coordinate reader must never split a number to
make a text fit. Before the fix, 22°30"S was read as 22°03'00" (-22.05),
3°40''S as 3°04'00", 100'W as 10°00' and 22m30 as 2°02'30"."""
import pytest

from mapara.points import parse_coord


@pytest.mark.parametrize("text,axis", [
    ('22°30"S', "y"), ("3°40''S", "y"), ("3°40”S", "y"), ("3°40″S", "y"),
    ('47°15"W', "x"), ("100'W", "x"), ("59'W", "x"), ("1230'W", "x"),
    ("530'15\"W", "x"), ("22m30", "y"), ("22 m", "y"), ("10m", "x"),
    ('4°5"S', "y"), ("12d5s S", "y"), ('100"W', "x"), ("3°40’’S", "y"),
])
def test_a_number_is_never_split(text, axis):
    with pytest.raises(ValueError):
        parse_coord(text, axis)


@pytest.mark.parametrize("text,axis,value", [
    ("3°40’36’’S", "y", -3.676667), ("3°40’ 36’’ S", "y", -3.676667),
    ("3°40'36''S", "y", -3.676667), ("47°34'48\"W", "x", -47.58),
    ("47 34 48 W", "x", -47.58), ("47°34.8'W", "x", -47.58),
    ("47d34m48sW", "x", -47.58), ("5 30", "y", 5.5), ("12 0 W", "x", -12.0),
    ("120 W", "x", -120.0), ("-47,58", "x", -47.58), ("22 S", "y", -22.0),
])
def test_usual_forms_still_read(text, axis, value):
    assert parse_coord(text, axis) == pytest.approx(value, abs=1e-6)


@pytest.mark.parametrize("text,value", [
    ("22°30´S", -22.5), ("22°30‘S", -22.5), ("22°30´15´´S", -22.504167),
    ("22°30‘15‘‘S", -22.504167), ("22°30’15’’S", -22.504167),
])
def test_acute_accent_and_opening_quote_mark_minutes_and_seconds(text, value):
    """Typed in Brazil, the acute accent and the opening quote often stand for
    the minute sign, doubled for seconds (approved for 1.0.0rc11)."""
    assert parse_coord(text, "y") == pytest.approx(value, abs=1e-6)


def test_seconds_without_minutes_give_a_reason_not_a_crash():
    """'4°5"S' raised TypeError, which stopped the command line."""
    with pytest.raises(ValueError, match="seconds without minutes"):
        parse_coord('4°5"S', "y")


def test_the_command_line_reader_skips_a_malformed_row(tmp_path):
    from mapara.points import read_csv
    f = tmp_path / "pts.csv"
    f.write_text('species,lat,lon\nAus bus,4°5"S,47 W\nAus bus,-3.5,-47\n',
                 encoding="utf-8")
    assert len(read_csv(f)) == 1
