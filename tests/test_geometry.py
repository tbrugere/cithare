import math

import pytest

from cithare.layout.geometry import (
    BandIndex,
    Pt,
    Rect,
    carried_shadow,
    corners,
    segment_hits_rect,
    segments_cross,
    shadow,
    strip_yrange,
)

R = Rect(0, 0, 10, 10)


def test_rect_overlap() -> None:
    assert R.overlaps(Rect(5, 5, 15, 15))
    assert not R.overlaps(Rect(10, 0, 20, 10)), "touching edges do not count"
    assert not R.overlaps(Rect(20, 20, 30, 30))


@pytest.mark.parametrize(
    ("a", "b", "c", "d", "expected"),
    [
        ((0, 0), (10, 10), (0, 10), (10, 0), True),  # X
        ((0, 0), (10, 0), (0, 5), (10, 5), False),  # parallel
        ((0, 0), (10, 0), (10, 0), (20, 5), False),  # chained at one end
        ((0, 0), (10, 0), (10, 0), (5, 0), True),  # folds back on itself
        ((0, 0), (10, 0), (10, 0), (20, 0), False),  # continues straight
        ((0, 0), (10, 0), (5, 0), (15, 0), True),  # collinear overlap
        ((0, 0), (10, 0), (5, 0), (5, 5), True),  # T
        ((0, 0), (4, 0), (5, -1), (5, 1), False),  # near miss
    ],
)
def test_segments_cross(
    a: tuple[float, float],
    b: tuple[float, float],
    c: tuple[float, float],
    d: tuple[float, float],
    expected: bool,
) -> None:
    assert segments_cross(a, b, c, d) is expected
    assert segments_cross(c, d, a, b) is expected


@pytest.mark.parametrize(
    ("a", "b", "expected"),
    [
        ((-5, 5), (15, 5), True),  # through
        ((5, 5), (20, 20), True),  # from inside
        ((-5, -5), (-1, 20), False),  # beside
        ((-5, 0), (15, 0), False),  # along the top edge
        ((-5, 15), (15, -5), True),  # diagonal through a corner region
    ],
)
def test_segment_hits_rect(
    a: tuple[float, float], b: tuple[float, float], expected: bool
) -> None:
    assert segment_hits_rect(a, b, R) is expected


def _brute_shadow(
    p: Pt, x: float, a: Pt, b: Pt, lo: float = -50.0, hi: float = 50.0, n: int = 20001
) -> tuple[float, float] | None:
    ys = [lo + (hi - lo) * k / (n - 1) for k in range(n)]
    hit = [y for y in ys if segments_cross(p, (x, y), a, b)]
    return (min(hit), max(hit)) if hit else None


@pytest.mark.parametrize(
    ("p", "x", "a", "b"),
    [
        ((0.0, 0.0), 10.0, (5.0, -1.0), (5.0, 1.0)),  # vertical wall
        ((0.0, 0.0), 10.0, (2.0, 3.0), (8.0, 1.0)),  # slanted
        ((0.0, 0.0), 10.0, (4.0, 2.0), (14.0, 2.0)),  # crosses the line x
        ((0.0, 0.0), 10.0, (12.0, -5.0), (12.0, 5.0)),  # beyond x
        ((10.0, 5.0), 0.0, (3.0, 2.0), (6.0, 9.0)),  # from the right
    ],
)
def test_shadow_of_a_segment(p: Pt, x: float, a: Pt, b: Pt) -> None:
    expected = _brute_shadow(p, x, a, b)
    got = shadow(p, x, [a, b])
    if expected is None:
        assert got is None or got[0] > 50 or got[1] < -50
    else:
        assert got is not None
        assert got[0] == pytest.approx(max(expected[0], -50), abs=0.02) or got[0] < -50
        assert got[1] == pytest.approx(min(expected[1], 50), abs=0.02) or got[1] > 50


def test_shadow_of_a_box() -> None:
    r = Rect(4.0, 1.0, 6.0, 2.0)
    got = shadow((0.0, 0.0), 10.0, corners(r))
    # Lowest ray through (6, 1): y = 10/6; highest through (4, 2): y = 5.
    assert got == pytest.approx((10 / 6, 5.0))
    for y in (1.0, 6.0):
        assert not segment_hits_rect((0.0, 0.0), (10.0, y), r)
    for y in (2.0, 4.5):
        assert segment_hits_rect((0.0, 0.0), (10.0, y), r)


def test_carried_shadow() -> None:
    """A label beside the moving end, from 2 to 6 mm right of it and 1 mm
    above to 1 mm below; the fixed end 20 mm to the right."""
    label = Rect(2.0, -1.0, 6.0, 1.0)
    p = (20.0, 0.0)
    span = carried_shadow(p, 0.0, corners(label))
    assert span is not None
    lo, hi = span
    for y in (lo - 0.01, hi + 0.01):
        assert not segment_hits_rect((0.0, y), p, label.shifted(0.0, y))
    for y in (lo + 0.01, (lo + hi) / 2, hi - 0.01):
        assert segment_hits_rect((0.0, y), p, label.shifted(0.0, y))
    assert carried_shadow((-20.0, 0.0), 0.0, corners(label)) is None


def test_vertical_shadow() -> None:
    assert shadow((5.0, 0.0), 5.0, [(5.0, -3.0), (5.0, -2.0)]) == (-math.inf, -2.0)
    assert shadow((5.0, 0.0), 5.0, [(5.0, 3.0), (6.0, 3.0)]) == (3.0, math.inf)
    assert shadow((5.0, 0.0), 5.0, [(6.0, -3.0), (7.0, 3.0)]) is None


def test_strip_yrange() -> None:
    assert strip_yrange((0.0, 0.0), (10.0, 10.0), 2.0, 4.0) == pytest.approx((2.0, 4.0))
    assert strip_yrange((0.0, 0.0), (2.0, 10.0), 2.0, 4.0) is None
    assert strip_yrange((3.0, 1.0), (3.0, 5.0), 2.0, 4.0) == (1.0, 5.0)


def test_band_index() -> None:
    index = BandIndex(10.0)
    index.put(1, 0.0, 5.0)
    index.put(2, 15.0, 35.0)
    index.put(3, -12.0, -11.0)
    assert index.near(4.0, 6.0) == {1}
    assert index.near(21.0, 22.0) == {2}
    assert index.near(-20.0, 100.0) == {1, 2, 3}
    index.put(1, 50.0, 51.0)  # moved
    assert index.near(0.0, 9.0) == set()
    assert index.near(55.0, 56.0) == {1}
