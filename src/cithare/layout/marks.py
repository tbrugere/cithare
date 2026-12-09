"""Marks added on top of the laid-out melody: bar lines.

They are placed once the events are, and never move them: the layout
(`cithare.layout.compact`) knows nothing of them.

Computation is in millimetres with plain floats, like the layout.
"""

import bisect
import math
from collections.abc import Sequence
from fractions import Fraction

from cithare.glyphs.symbols import core_bbox
from cithare.layout.geometry import Pt, Rect
from cithare.layout.placed import BarLine, Placed
from cithare.layout.units import Q_, mm, to_mm

BAR_LENGTH = 1.6
"""Length of a bar line across the melody line, in staff spaces."""


def core_rect(p: Placed, space: float) -> Rect:
    """Box of what the melody line meets on a placed event (see
    `core_bbox`), on the page, in mm."""
    b = core_bbox(p.symbol)
    return Rect(
        b.left * space, b.top * space, b.right * space, b.bottom * space
    ).shifted(to_mm(p.x), to_mm(p.y))


def _exit(p: Pt, d: Pt, r: Rect) -> float:
    """How far (in units of `d`) one goes from `p` along `d` before leaving
    `r`; 0 if `p` is outside."""
    t = math.inf
    for coord, step, low, high in (
        (p[0], d[0], r.left, r.right),
        (p[1], d[1], r.top, r.bottom),
    ):
        if not low <= coord <= high:
            return 0.0
        if step > 0:
            t = min(t, (high - coord) / step)
        elif step < 0:
            t = min(t, (low - coord) / step)
    return 0.0 if t == math.inf else t


def link_point(a: Placed, b: Placed, space: float) -> tuple[Pt, float]:
    """Middle of the visible part of the line from `a` to `b` (outside the
    note heads and rests), and the line's direction in degrees, clockwise from the x
    axis."""
    pa, pb = (to_mm(a.x), to_mm(a.y)), (to_mm(b.x), to_mm(b.y))
    d = (pb[0] - pa[0], pb[1] - pa[1])
    if d == (0.0, 0.0):
        return pa, 90.0
    start = _exit(pa, d, core_rect(a, space))
    end = 1 - _exit(pb, (-d[0], -d[1]), core_rect(b, space))
    t = (start + end) / 2 if start < end else 0.5
    angle = math.degrees(math.atan2(d[1], d[0]))
    return (pa[0] + t * d[0], pa[1] + t * d[1]), angle


def bar_lines(
    bars: Sequence[Fraction],
    offsets: Sequence[Fraction],
    placed: Sequence[Placed],
    space: float,
) -> list[BarLine]:
    """A bar line for each bar between two events, on the line joining
    them.

    Events fill the time, so a bar falls at the start of an event; it goes
    on the line coming into that event, halfway along its visible part
    (docs/layout.md). None at the start, nor inside the last event.
    """
    result: list[BarLine] = []
    for bar in bars:
        i = bisect.bisect_left(offsets, bar)  # first event at or after it
        if bar <= 0 or i >= len(placed):
            continue
        (x, y), angle = link_point(placed[i - 1], placed[i], space)
        result.append(BarLine(Q_(x, mm), Q_(y, mm), angle))
    return result
