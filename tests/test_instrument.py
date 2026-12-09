from dataclasses import replace

import pytest

from cithare.instrument import Instrument
from cithare.units import Q_, degree, mm, to_mm, to_pt

T = Instrument()


def test_string_x() -> None:
    assert to_mm(T.string_x(0)) == pytest.approx(11.5)
    assert to_mm(T.string_x(2)) == pytest.approx(29.5)


def test_string_count() -> None:
    assert T.string_count() == 23


def test_cut_starts_at_offset() -> None:
    top, _ = T.cut_line(shift=0)
    assert to_mm(top.x) == pytest.approx(128.5)
    assert to_mm(top.y) == pytest.approx(0.0)


def test_cut_moves_left_with_shift() -> None:
    top0, _ = T.cut_line(shift=0)
    top3, _ = T.cut_line(shift=3)
    assert to_mm(top0.x - top3.x) == pytest.approx(27.0)


def test_cut_leaves_by_right_edge() -> None:
    _, bottom = T.cut_line(shift=0)
    assert to_mm(bottom.x) == pytest.approx(210.0)
    assert 0 < to_mm(bottom.y) < 297


def test_cut_leaves_by_bottom_edge_when_steep() -> None:
    steep = replace(T, cut_angle=Q_(5.0, degree))
    _, bottom = steep.cut_line(shift=0)
    assert to_mm(bottom.y) == pytest.approx(297.0)
    assert to_mm(bottom.x) < 210


def test_points_are_pdf_points() -> None:
    assert to_pt(Q_(25.4, mm)) == pytest.approx(72.0)
