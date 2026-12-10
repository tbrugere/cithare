"""Marks added on top of the laid-out melody: bar lines, repeat signs,
ending numbers, segno, coda and jumps.

They are placed once the events are, and never move them: the layout
(`cithare.layout.compact`) knows nothing of them. Texts go next to their
event, where they hit nothing if possible (docs/layout.md).

Computation is in millimetres with plain floats, like the layout.
"""

import bisect
import itertools
import logging
import math
from collections.abc import Sequence
from dataclasses import dataclass

from cithare.glyphs import smufl
from cithare.glyphs.symbols import bbox, core_bbox
from cithare.layout.geometry import (
    Pt,
    Rect,
    bounding,
    segment_hits_rect,
    segments_cross,
)
from cithare.layout.instrument import Sheet
from cithare.layout.placed import Annotation, BarLine, ChordLabel, Layout, Placed
from cithare.layout.text import Font, ink_box
from cithare.layout.units import Q_, mm, to_mm
from cithare.music.score import Chord, Repeat, Score, Sign

log = logging.getLogger(__name__)

BAR_LENGTH = 1.6
"""Length of a bar line across the melody line, in staff spaces."""
REPEAT_LENGTH = 2.4
"""Length of a repeat sign across the melody line, in staff spaces."""
REPEAT_GAP = 0.3
"""Between the two halves of a :‖: sign, in staff spaces."""
MARK_FONT = Font(bold=True, size=3.0)
"""Ending numbers, jumps."""
SIGN_SCALE = 0.55
"""Size of the segno and coda glyphs, in staff spaces of the melody."""
SIGN_GLYPHS = {Sign.SEGNO: smufl.SEGNO, Sign.CODA: smufl.CODA}
MARK_GAP = 0.6
"""Between an event and a text next to it, in mm."""


def repeat_scale(space: float) -> float:
    """Size of a staff space for the repeat glyphs (`smufl.REPEAT_LEFT` is
    4 staff spaces tall), in mm."""
    return REPEAT_LENGTH * space / 4


def repeat_width(space: float) -> float:
    """Extent of one repeat sign along the melody line, in mm."""
    b = smufl.REPEAT_LEFT.bbox
    return (b.right - b.left) * repeat_scale(space)


def symbol_rect(p: Placed, space: float) -> Rect:
    """Box of a placed event's symbol, on the page, in mm."""
    b = bbox(p.symbol)
    return Rect(
        b.left * space, b.top * space, b.right * space, b.bottom * space
    ).shifted(to_mm(p.x), to_mm(p.y))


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


def link_point(
    a: Placed,
    b: Placed,
    space: float,
    clear: "_TickObstacles | None" = None,
    reach: tuple[float, float] = (0.0, 0.0),
) -> tuple[Pt, float]:
    """A point on the visible part of the line from `a` to `b` (outside
    the note heads and rests), and the line's direction in degrees,
    clockwise from the x axis.

    The middle of that part; or, with `clear`, the point nearest to it,
    among `TICK_CANDIDATES` along it, where a mark reaching `reach` (half
    its length across the line, half its width along it) hits nothing,
    else the fewest obstacles."""
    pa, pb = (to_mm(a.x), to_mm(a.y)), (to_mm(b.x), to_mm(b.y))
    d = (pb[0] - pa[0], pb[1] - pa[1])
    if d == (0.0, 0.0):
        return pa, 90.0
    start = _exit(pa, d, core_rect(a, space))
    end = 1 - _exit(pb, (-d[0], -d[1]), core_rect(b, space))
    angle = math.degrees(math.atan2(d[1], d[0]))
    mid = (start + end) / 2 if start < end else 0.5
    if clear is None or start >= end:
        return (pa[0] + mid * d[0], pa[1] + mid * d[1]), angle

    def at(t: float) -> Pt:
        return pa[0] + t * d[0], pa[1] + t * d[1]

    # The middle first, then further and further on either side: the
    # first that touches nothing wins, usually the middle itself.
    step = (end - start) / TICK_CANDIDATES
    ts = [
        mid + sign * k * step
        for k in range(TICK_CANDIDATES // 2 + 1)
        for sign in (1, -1)
    ]
    best: tuple[int, float] | None = None
    for t in ts[1:]:  # ts[0] == ts[1]: k = 0 twice
        hits = clear.hits(at(t), angle, reach)
        if hits == 0:
            return at(t), angle
        if best is None or hits < best[0]:
            best = (hits, t)
    assert best is not None
    return at(best[1]), angle


TICK_CANDIDATES = 9
"""Positions tried along a link for a bar line or repeat sign, evenly
spread over its visible part."""


@dataclass
class _TickObstacles:
    """What a bar line or repeat sign should not touch: every glyph (with
    stems and flags), every chord label, every line but its own."""

    rects: list[Rect]
    lines: list[tuple[Pt, Pt]]
    own: int = -1
    """Index in `lines` of the line the mark sits on."""

    def hits(self, centre: Pt, angle: float, reach: tuple[float, float]) -> int:
        across, along = reach
        u = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        n = -u[1], u[0]
        ticks = []
        for k in (-1, 0, 1) if along > 0 else (0,):
            cx, cy = centre[0] + k * along * u[0], centre[1] + k * along * u[1]
            ticks.append(
                (
                    (cx - across * n[0], cy - across * n[1]),
                    (cx + across * n[0], cy + across * n[1]),
                )
            )
        box = bounding([p for t in ticks for p in t])
        count = 0
        for r in self.rects:
            if not box.apart(r):
                count += any(segment_hits_rect(p, q, r) for p, q in ticks)
        for k, (a, b) in enumerate(self.lines):
            if k != self.own and not box.apart(bounding([a, b])):
                count += any(segments_cross(p, q, a, b) for p, q in ticks)
        return count


def bar_lines(
    score: Score,
    placed: Sequence[Placed],
    space: float,
    labels: Sequence[Rect] = (),
    *,
    plain: bool = True,
) -> list[BarLine]:
    """A bar line for each bar between two events, on the line joining
    them; repeat signs instead where the score has some.

    Events fill the time, so a bar falls at the start of an event; it goes
    on the line coming into that event, on its visible part, near the
    middle where it touches nothing (glyphs, `labels`, other lines) if it
    can (docs/layout.md). Repeat signs only, without `plain`. No plain bar
    line at the start, nor inside the last event; a repeat sign there goes
    above the first event or below the last.
    """
    offsets = score.offsets()
    end = score.duration
    starts = {r.offset for r in score.repeats if r.repeat is Repeat.START}
    ends = {r.offset for r in score.repeats if r.repeat is Repeat.END}
    points = [(to_mm(p.x), to_mm(p.y)) for p in placed]
    clear = _TickObstacles(
        [symbol_rect(p, space) for p in placed] + list(labels),
        list(itertools.pairwise(points)),
    )
    result: list[BarLine] = []
    bars = score.bars if plain else []
    for offset in sorted({*bars, *starts, *ends}):
        flags = (offset in starts, offset in ends)
        i = bisect.bisect_left(offsets, offset)  # first event at or after it
        if offset > 0 and i < len(placed):
            clear.own = i - 1
            (x, y), angle = link_point(
                placed[i - 1], placed[i], space, clear, _reach(flags, space)
            )
        elif any(flags) and offset == 0:
            r = symbol_rect(placed[0], space)
            x, y, angle = to_mm(placed[0].x), r.top - _outside(flags, space), 90.0
        elif any(flags) and offset >= end:
            r = symbol_rect(placed[-1], space)
            x, y, angle = to_mm(placed[-1].x), r.bottom + _outside(flags, space), 90.0
        else:
            continue
        result.append(BarLine(Q_(x, mm), Q_(y, mm), angle, *flags))
    return result


def _reach(flags: tuple[bool, bool], space: float) -> tuple[float, float]:
    """Half length across the line, half width along it, of a bar line or
    repeat sign."""
    if not any(flags):
        return BAR_LENGTH * space / 2, 0.0
    halves = 2 if all(flags) else 1
    return REPEAT_LENGTH * space / 2, halves * repeat_width(space) / 2


def _outside(flags: tuple[bool, bool], space: float) -> float:
    """From a head to the centre of a repeat sign drawn beyond it."""
    halves = 2 if all(flags) else 1
    return MARK_GAP + halves * repeat_width(space) / 2 + REPEAT_GAP * space


def bar_line_rect(bar: BarLine, space: float) -> Rect:
    """Box around a bar line or repeat sign, in mm."""
    half = (REPEAT_LENGTH if bar.repeat_start or bar.repeat_end else BAR_LENGTH) / 2
    reach = half * space + repeat_width(space)
    x, y = to_mm(bar.x), to_mm(bar.y)
    return Rect(x - reach, y - reach, x + reach, y + reach)


# --- Chord labels


LABEL_GAPS = (0.6, 1.5, 3.0)
"""Between a note's glyph and its chord label, tried in turn, in mm."""
LABEL_SHIFTS = (0.0, -0.6, 0.6, -1.2, 1.2, -1.8, 1.8)
"""Label heights tried, in label heights above (-) or below the head."""
LABEL_PADDING = 0.3
"""Kept free around a chord label, in mm."""


def chord_labels(
    chords: dict[int, Chord],
    placed: Sequence[Placed],
    space: float,
    font: Font,
    sheet: Sheet,
    top: float,
) -> list[ChordLabel]:
    """A label for each chord change, next to its event (`chords`: by event
    index), placed once the events are: the nearest position around the
    event that touches no glyph, no line and no label placed before, and
    stays on the page (docs/layout.md). Without one, the nearest of those
    that touch the fewest, with a warning."""
    glyphs = [symbol_rect(p, space) for p in placed]
    points = [(to_mm(p.x), to_mm(p.y)) for p in placed]
    zone = Obstacles([], list(itertools.pairwise(points)), sheet, top)
    result: list[ChordLabel] = []
    labels: list[Rect] = []
    for i, chord in sorted(chords.items()):
        ink = ink_box(chord.symbol, font)
        tries = _label_candidates(ink, glyphs[i], points[i])
        zone.rects = glyphs + labels
        clear = [o for o in tries if zone.clear(ink.shifted(*o).grown(LABEL_PADDING))]
        if clear:
            origin = clear[0]
        else:
            origin = min(tries, key=lambda o: zone.hits(ink.shifted(*o)))
            log.warning("chord %s at event %d: no free place", chord.symbol, i + 1)
        labels.append(ink.shifted(*origin).grown(LABEL_PADDING))
        result.append(ChordLabel(chord.symbol, Q_(origin[0], mm), Q_(origin[1], mm)))
    return result


def _label_candidates(ink: Rect, glyph: Rect, head: Pt) -> list[Pt]:
    """Origins (start of baseline) of a label of box `ink` around an event
    of box `glyph` and reference point `head`: right or left, level with
    the head or above or below, close or further; nearest first."""
    x, y = head
    height = ink.bottom - ink.top
    middle = y - (ink.top + ink.bottom) / 2
    found: list[tuple[float, int, Pt]] = []
    for shift in LABEL_SHIFTS:
        for gap in LABEL_GAPS:
            for origin_x in (
                glyph.right + gap - ink.left,
                glyph.left - gap - ink.right,
            ):
                o = (origin_x, middle + shift * height)
                r = ink.shifted(*o)
                d = math.hypot((r.left + r.right) / 2 - x, (r.top + r.bottom) / 2 - y)
                found.append((d, len(found), o))
    return [o for _, _, o in sorted(found)]


# --- Texts next to events


@dataclass
class Obstacles:
    """What a mark placed after the notes must not touch: inside the page,
    below `top` and the cut line, off `rects` and `lines`."""

    rects: list[Rect]
    lines: list[tuple[Pt, Pt]]
    sheet: Sheet
    top: float

    def clear(self, r: Rect) -> bool:
        width = to_mm(self.sheet.page.width)
        wall = to_mm(self.sheet.wall_y(Q_(r.right, mm)))
        if r.left < 0 or r.right > width or r.top < max(self.top, wall):
            return False
        return not any(r.overlaps(o) for o in self.rects) and not any(
            segment_hits_rect(a, b, r) for a, b in self.lines
        )

    def hits(self, r: Rect) -> int:
        return sum(r.overlaps(o) for o in self.rects) + sum(
            segment_hits_rect(a, b, r) for a, b in self.lines
        )


def annotation_parts(
    text: str, sign: Sign | None, space: float
) -> tuple[Rect, Pt | None]:
    """Box of an annotation (text, then sign), and the centre of its sign
    glyph, relative to the start of the text's baseline, in mm."""
    ink = ink_box(text, MARK_FONT) if text else None
    if sign is None:
        assert ink is not None, "an annotation needs a text or a sign"
        return ink, None
    b = SIGN_GLYPHS[sign].bbox
    size = SIGN_SCALE * space
    w, h = (b.right - b.left) * size, (b.bottom - b.top) * size
    if ink is None:
        cx, cy = w / 2, -MARK_FONT.size * 0.35
    else:
        cx, cy = ink.right + MARK_GAP / 2 + w / 2, (ink.top + ink.bottom) / 2
    glyph = Rect(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
    box = glyph if ink is None else bounding([], (ink, glyph))
    return box, (cx, cy)


def _candidates(ink: Rect, near: Rect, y: float) -> list[Pt]:
    """Origins (start of baseline) putting a text of box `ink` around the
    box `near` of an event whose head is at height `y`: left, right, then
    above and below on either side."""
    g = MARK_GAP
    middle = y - (ink.top + ink.bottom) / 2
    left = near.left - g - ink.right
    right = near.right + g - ink.left
    above = near.top - g - ink.bottom
    below = near.bottom + g - ink.top
    return [
        (left, middle),
        (right, middle),
        (left, above),
        (right, above),
        (left, below),
        (right, below),
    ]


def annotations(
    score: Score,
    sheet: Sheet,
    placed: Sequence[Placed],
    labels: Sequence[ChordLabel],
    chord_font: Font,
    bars: Sequence[BarLine],
    space: float,
    top: float,
) -> list[Annotation]:
    """Ending numbers ("1.", "2."), next to the first event of the ending;
    segno and coda next to the event they mark; jumps ("D.C. al Fine", "To
    Coda" and its sign) next to the event they follow."""
    offsets = score.offsets()
    events = [symbol_rect(p, space) for p in placed]
    points = [(to_mm(p.x), to_mm(p.y)) for p in placed]
    obstacles = Obstacles(
        [
            *events,
            *(
                ink_box(label.text, chord_font).shifted(to_mm(label.x), to_mm(label.y))
                for label in labels
            ),
            *(bar_line_rect(b, space) for b in bars),
        ],
        list(itertools.pairwise(points)),
        sheet,
        top,
    )
    wanted: list[tuple[int, str, Sign | None]] = [
        (bisect.bisect_right(offsets, e.offset) - 1, f"{e.number}.", None)
        for e in score.endings
    ]
    for nav in score.navigation:
        if nav.at_end:  # the event ending at (or holding) the offset
            i = max(0, bisect.bisect_left(offsets, nav.offset) - 1)
        else:  # the event starting at (or holding) it
            i = bisect.bisect_right(offsets, nav.offset) - 1
        wanted.append((i, nav.text, nav.sign))
    result: list[Annotation] = []
    for i, text, sign in wanted:
        ink, _ = annotation_parts(text, sign, space)
        options = _candidates(ink, events[i], points[i][1])
        free = [o for o in options if obstacles.clear(ink.shifted(*o))]
        if free:
            x, y = free[0]
        else:
            x, y = min(options, key=lambda o: obstacles.hits(ink.shifted(*o)))
            log.warning(
                "%r: no free room next to event %d, drawn over",
                text or sign,
                i + 1,
            )
        obstacles.rects.append(ink.shifted(x, y))
        result.append(Annotation(text, Q_(x, mm), Q_(y, mm), sign))
    return result


def layout_obstacles(layout: Layout, top: float) -> Obstacles:
    """Everything drawn by `layout`: events, lines, chord labels, bar
    lines, annotations."""
    space = to_mm(layout.staff_space)
    points = [(to_mm(p.x), to_mm(p.y)) for p in layout.placed]
    return Obstacles(
        [
            *(symbol_rect(p, space) for p in layout.placed),
            *(
                ink_box(label.text, layout.chord_font).shifted(
                    to_mm(label.x), to_mm(label.y)
                )
                for label in layout.labels
            ),
            *(bar_line_rect(b, space) for b in layout.bars),
            *(
                annotation_parts(a.text, a.sign, space)[0].shifted(
                    to_mm(a.x), to_mm(a.y)
                )
                for a in layout.annotations
            ),
        ],
        list(itertools.pairwise(points)),
        layout.sheet,
        top,
    )
