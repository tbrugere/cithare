from dataclasses import replace

import pytest

from cithare.layout.instrument import Instrument, Page, Sheet
from cithare.layout.units import Q_, degree, mm, to_mm, to_pt
from cithare.music.score import Pitch

SHEET = Sheet()
C4, D4, DS4 = Pitch.parse("C4"), Pitch.parse("D4"), Pitch.parse("D#4")


def test_points_are_pdf_points() -> None:
    assert to_pt(Q_(25.4, mm)) == pytest.approx(72.0)


def test_string_index() -> None:
    inst = Instrument()
    assert inst.string_index(C4) == 0
    assert inst.string_index(DS4) == 3
    with pytest.raises(ValueError):
        inst.string_index(Pitch.parse("B3"))


def test_strings_get_shorter_along_the_wall() -> None:
    inst = Instrument(wall_angle=Q_(45.0, degree))
    assert to_mm(inst.string_length(0)) == pytest.approx(477.0)
    assert to_mm(inst.string_length(2)) == pytest.approx(477.0 - 18.0)


def test_string_x() -> None:
    assert to_mm(SHEET.string_x(0)) == pytest.approx(11.5)
    assert to_mm(SHEET.string_x(2)) == pytest.approx(29.5)
    assert SHEET.string_count() == 23


def test_leftmost_below_instrument_rejected() -> None:
    with pytest.raises(ValueError):
        Sheet(leftmost=Pitch.parse("B3"))


def test_note_x_follows_leftmost() -> None:
    sheet = Sheet(leftmost=D4)
    assert sheet.shift == 2
    assert to_mm(sheet.note_x(D4)) == pytest.approx(11.5)
    assert to_mm(sheet.note_x(Pitch.parse("E4"))) == pytest.approx(29.5)


def test_wall_meets_lowest_string_at_its_length() -> None:
    """The sheet's bottom edge is at the foot of the strings."""
    y = SHEET.wall_y(SHEET.string_x(0))
    assert to_mm(Q_(297.0, mm) - y) == pytest.approx(477.0)
    sheet = Sheet(leftmost=DS4)
    y = sheet.wall_y(sheet.string_x(0))
    assert to_mm(Q_(297.0, mm) - y) == pytest.approx(
        to_mm(sheet.instrument.string_length(3))
    )


def test_defaults_match_the_examples() -> None:
    """Cut crossing the page top at leftmost string + 117 mm, 33 degrees
    from the vertical."""
    cut = SHEET.cut_line()
    assert cut is not None
    top, bottom = cut
    assert to_mm(top.y) == pytest.approx(0.0)
    assert to_mm(top.x) == pytest.approx(11.5 + 117.0, abs=0.5)
    assert to_mm(bottom.x) == pytest.approx(210.0)
    dx, dy = to_mm(bottom.x - top.x), to_mm(bottom.y - top.y)
    assert dx / dy == pytest.approx(0.649, abs=0.001)


def test_cut_moves_left_with_leftmost() -> None:
    """Measured on the examples: -18 mm for D, -27 mm for D#."""
    top_c = SHEET.cut_line()
    top_d = Sheet(leftmost=D4).cut_line()
    top_ds = Sheet(leftmost=DS4).cut_line()
    assert top_c and top_d and top_ds
    assert to_mm(top_c[0].x - top_d[0].x) == pytest.approx(18.0)
    assert to_mm(top_c[0].x - top_ds[0].x) == pytest.approx(27.0)


def test_cut_leaves_by_bottom_edge_when_steep() -> None:
    sheet = Sheet(instrument=replace(Instrument(), wall_angle=Q_(85.0, degree)))
    cut = sheet.cut_line()
    assert cut is not None
    _, bottom = cut
    assert to_mm(bottom.y) == pytest.approx(297.0)
    assert to_mm(bottom.x) < 210


def test_cut_enters_by_left_edge_when_strings_are_short() -> None:
    sheet = Sheet(instrument=Instrument(frame_height=Q_(250.0, mm)))
    cut = sheet.cut_line()
    assert cut is not None
    top = cut[0]  # horizontal left of the lowest string, then the slope
    assert to_mm(top.x) == pytest.approx(0.0)
    assert 0 < to_mm(top.y) < 297


def test_no_cut_when_strings_are_long() -> None:
    sheet = Sheet(instrument=Instrument(frame_height=Q_(2000.0, mm)))
    assert sheet.cut_line() is None


def test_frame_horizontal_then_sloping() -> None:
    """A frame lower than the page over the lowest strings: the cut runs
    along it, then down the slope."""
    inst = Instrument(frame_height=Q_(250.0, mm), slope_start=Q_(50.0, mm))
    sheet = Sheet(instrument=inst)
    cut = sheet.cut_line()
    assert cut is not None
    assert len(cut) == 3
    left, knee, bottom = cut
    assert to_mm(left.x) == pytest.approx(0.0)
    assert to_mm(left.y) == to_mm(knee.y) == pytest.approx(297.0 - 250.0)
    assert to_mm(knee.x) == pytest.approx(11.5 + 50.0)
    assert to_mm(bottom.y) == pytest.approx(297.0) or to_mm(bottom.x) == 210
    assert inst.string_length(0) == inst.string_length(5) == Q_(250.0, mm)
    assert to_mm(inst.string_length(10)) < 250.0


def test_frame_above_the_page_over_the_horizontal_part() -> None:
    """The horizontal part above the page: only the slope crosses it,
    further right the later it starts."""
    early = Sheet(instrument=Instrument(frame_height=Q_(400.0, mm)))
    late = Sheet(
        instrument=Instrument(frame_height=Q_(400.0, mm), slope_start=Q_(30.0, mm))
    )
    cut_early, cut_late = early.cut_line(), late.cut_line()
    assert cut_early is not None and cut_late is not None
    assert len(cut_early) == len(cut_late) == 2
    assert to_mm(cut_late[0].y) == pytest.approx(0.0)
    assert to_mm(cut_late[0].x) == pytest.approx(to_mm(cut_early[0].x) + 30.0)


def test_strings_of_the_instrument_bound_the_sheet() -> None:
    wide = Page(width=Q_(420.0, mm))
    assert Sheet(page=wide).string_count() == 25
    assert Sheet(page=wide, leftmost=Pitch.parse("C5")).string_count() == 13
    assert Sheet().string_count() == 23  # A4: the page is the limit
    assert Instrument().highest_note == Pitch.parse("C6")
