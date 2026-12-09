import pytest

from cithare.layout.geometry import Rect, segment_hits_rect, segments_cross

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
