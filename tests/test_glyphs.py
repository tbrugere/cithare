import pytest

from cithare.glyphs import smufl
from cithare.glyphs.smufl import ClosePath, CurveTo, Glyph, LineTo, MoveTo, Point


def end_points(g: Glyph) -> list[Point]:
    """End points of segments lie on the outline, hence inside a tight
    bounding box; control points may not."""
    return [c.to for c in g.outline if isinstance(c, MoveTo | LineTo | CurveTo)]


@pytest.mark.parametrize("g", smufl.ALL, ids=lambda g: g.name)
def test_outline_shape(g: Glyph) -> None:
    assert g.outline
    assert isinstance(g.outline[0], MoveTo)
    assert isinstance(g.outline[-1], ClosePath)


@pytest.mark.parametrize("g", smufl.ALL, ids=lambda g: g.name)
def test_sane_bbox(g: Glyph) -> None:
    b = g.bbox
    eps = 1e-3
    assert b.right > b.left
    assert b.bottom > b.top, "y points down"
    assert b.right - b.left < 5 and b.bottom - b.top < 5
    assert -1 < b.left < 1 and b.top > -5 and b.bottom < 5
    for p in end_points(g):
        assert b.left - eps <= p.x <= b.right + eps
        assert b.top - eps <= p.y <= b.bottom + eps


def test_unique_names() -> None:
    names = [g.name for g in smufl.ALL]
    assert len(names) == len(set(names)) == 29


def test_black_head_stem_anchors() -> None:
    g = smufl.NOTEHEAD_BLACK
    up, down = g.anchors["stemUpSE"], g.anchors["stemDownNW"]
    assert up.x == pytest.approx(g.bbox.right)
    assert up.y < 0, "up stem above the middle (y down)"
    assert down.x == pytest.approx(g.bbox.left)
    assert down.y > 0, "down stem below the middle (y down)"


def test_black_head_is_one_staff_space() -> None:
    b = smufl.NOTEHEAD_BLACK.bbox
    assert b.bottom - b.top == pytest.approx(1.0)


def test_flag_directions() -> None:
    assert smufl.FLAG_8TH_UP.bbox.bottom > 1, "hangs below the stem end"
    assert smufl.FLAG_8TH_DOWN.bbox.top < -1, "rises above the stem end"
