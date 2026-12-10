"""Melody layout by compaction: start from a valid layout, then raise notes.

See docs/layout.md.

1. Start: every event goes below the previous one, its box clear of the
   previous box. The y increase strictly, so each line has its own band
   of the page: no two lines cross, and no line crosses another event's
   box. This start may run past the bottom of the page.
2. Sweeps: in melody order, move each event to the highest position (any
   of its options) where the whole layout stays valid, checked against
   every other event, before and after it. Each sweep moves an event up
   by at most `Style.max_move`: unlimited, early notes shoot up and leave
   long diagonals that block the following ones, while small moves let a
   steep line appear only if it keeps paying off over several sweeps.
   Sweeps repeat until nothing moves, then free sweeps finish, all within
   `Style.time_limit`.
3. Check that everything fits on the page.

The layout is valid at every step, so there is no dead end: a note cannot
rise into a pocket that would leave the next one nowhere to go, since the
next one is already placed and checked against.

Placement of each event: x is its string's; a rest sits halfway between
its neighbouring notes. Each event tries its glyph options in order, each
with its chord label on the right, then on the left. Valid means:

- boxes inside the page, below the header and the cut line (the bottom
  of the page is only checked at the end);
- no box overlaps another event's box;
- no two lines cross, except at a shared end;
- no line crosses a box, except its two ends'.

Computation is in millimetres with plain floats (see `geometry`).
"""

import bisect
import heapq
import itertools
import logging
import math
import time
from dataclasses import dataclass, field
from fractions import Fraction

from cithare.glyphs.symbols import Symbol, bbox
from cithare.layout.anneal import BAND, Annealer, Energy, Schedule
from cithare.layout.geometry import (
    EPS,
    BandIndex,
    Pt,
    Rect,
    bounding,
    carried_shadow,
    corners,
    segment_hits_rect,
    segments_cross,
    shadow,
    strip_yrange,
)
from cithare.layout.instrument import Sheet
from cithare.layout.marks import annotations, bar_lines
from cithare.layout.placed import ChordLabel, Layout, Placed
from cithare.layout.text import Font, ink_box
from cithare.layout.units import Q_, Length, mm, to_mm
from cithare.music.score import Chord, Event, Free, Note, OnString, Score

log = logging.getLogger(__name__)

MOVE_EPS = 1e-6
MARGIN = 1e-5
LABELS = slice(1, None)
"""An event's boxes: its glyph's, then its chord label's if any. Its own
lines start at its glyph, but must miss its label."""
"""Kept between an event and the end of an interval it was pushed to."""
MAX_RETRIES = 50
"""Rejections by the exact tests before giving up on an event."""

type _Interval = tuple[float, float, tuple[int, ...]]
"""Forbidden heights [a, b], and the events whose objects forbid them."""


class LayoutError(ValueError):
    pass


@dataclass(frozen=True)
class Style:
    staff_space: Length = Q_(2.2, mm)
    """Size of the symbols; a note head is one staff space tall."""
    padding: Length = Q_(0.3, mm)
    """Kept free around every box."""
    chord_font: Font = field(default_factory=lambda: Font(bold=True, size=3.5))
    chord_gap: Length = Q_(0.6, mm)
    """Between a note and its chord label."""
    header: Length = Q_(25.0, mm)
    """Kept free at the top of the page, for the title."""
    footer: Length = Q_(10.0, mm)
    """Kept free at the bottom of the page, for the string names."""
    step: Length = Q_(0.25, mm)
    """Smallest move worth making (and resolution of block moves)."""
    max_move: Length | None = Q_(4.4, mm)
    """How far an event may move up in one sweep (2 staff spaces), so that
    no note shoots up at once; later sweeps can move it further if that
    still helps. Once nothing moves, free sweeps finish the job. None for
    no limit."""
    max_rise: Length | None = None
    """Hard limit on rising above the previous event, in every sweep; None
    for no limit."""
    approach_drop: Length = Q_(2.2, mm)
    """During the first sweeps, which bring the events up from the stacked
    start, how far below the previous event each event stays (1 staff
    space): a tight descending staircase leaves the later sweeps more room
    than letting notes rise at once (docs/layout.md)."""
    fallback_gain: Length = Q_(10.0, mm)
    """How much higher a less preferred glyph (a lying rest) must let an
    event go to be chosen."""
    block_rise: Length = Q_(4.4, mm)
    """How far above the previous event a moved block may bring its first
    event (2 staff spaces); bounds the search."""
    phrase: int = 4
    """Measures per phrase, for block moves (phrases are not marked in
    the input; 4 measures suits most songs)."""
    room_first: bool = True
    """Raise first the airiest events (`compact_by_room`);
    sweeps only finish the job if that is not enough."""
    anneal: Schedule | None = field(default_factory=Schedule)
    """Simulated annealing after the compaction; None to skip it."""
    energy: Energy = field(default_factory=Energy)
    time_limit: float = 10.0
    """Seconds of sweeping before keeping the current (valid) layout."""


@dataclass(frozen=True)
class _Option:
    symbol: Symbol
    rects: tuple[Rect, ...]
    """Symbol box, then label box if any; relative to the reference point."""
    label_origin: Pt | None
    """Relative start of the label's baseline."""
    rank: int = 0
    """Preference of the glyph among the event's options (0: preferred)."""


class _Compactor:
    def __init__(
        self, sheet: Sheet, style: Style, xs: list[float], options: list[list[_Option]]
    ) -> None:
        self.width = to_mm(sheet.page.width)
        self.top = to_mm(style.header)
        self.step = to_mm(style.step)
        self.max_rise = _mm_or_none(style.max_rise)
        self.max_move: float | None = None
        """How far an event may move up in one sweep."""
        # Skipping attempts that cannot succeed (see raise_event).
        self._clock = 0
        self._moved_at = [0] * len(xs)
        self._tried_at = [0] * len(xs)
        self._blocked_by: list[set[int] | None] = [None] * len(xs)
        self._blockers: set[int] = set()
        self.wall0 = to_mm(sheet.wall_y(Q_(0.0, mm)))
        self.wall_slope = (
            to_mm(sheet.wall_y(sheet.page.width)) - self.wall0
        ) / self.width
        self.xs = xs
        self.options = options
        self.choice = [0] * len(xs)
        self.ys = [0.0] * len(xs)
        self.rects: list[tuple[Rect, ...]] = [() for _ in xs]
        self.event_index = BandIndex(BAND)
        self.line_index = BandIndex(BAND)
        """Events (their boxes) and lines (by first event) by band of the
        page, to look only near what moves."""
        self.bottom = math.inf
        """Lowest page position; `below` holds the events past it."""
        self.below: set[int] = set()
        self.block_rise = to_mm(style.block_rise)
        self.fallback_gain = to_mm(style.fallback_gain)
        self.block_ends: dict[int, list[int]] = {}
        """For an event starting a measure, the ends (exclusive) of the
        blocks to try from it: the end of the score, of the phrase, of the
        measure."""

    # --- State

    def _rects_at(self, i: int, option: _Option, y: float) -> tuple[Rect, ...]:
        return tuple(r.shifted(self.xs[i], y) for r in option.rects)

    def _set(self, i: int, choice: int, y: float) -> None:
        self.choice[i] = choice
        self.ys[i] = y
        self.rects[i] = self._rects_at(i, self.options[i][choice], y)
        rects = self.rects[i]
        self.event_index.put(i, min(r.top for r in rects), max(r.bottom for r in rects))
        for k in (i - 1, i):
            if 0 <= k < len(self.xs) - 1:
                y0, y1 = self.ys[k], self.ys[k + 1]
                self.line_index.put(k, min(y0, y1), max(y0, y1))
        if max(r.bottom for r in self.rects[i]) > self.bottom:
            self.below.add(i)
        else:
            self.below.discard(i)

    @property
    def fits(self) -> bool:
        return not self.below

    def _ref(self, i: int) -> Pt:
        return (self.xs[i], self.ys[i])

    # --- Start

    def start(self) -> None:
        """Each event below the previous one, and low enough that the line
        coming in misses both chord labels: valid by construction. Of the
        preferred glyph's options (label sides), the highest."""
        previous_bottom = -math.inf
        for i, opts in enumerate(self.options):
            placed = [
                (self._start_y(i, option, previous_bottom), c)
                for c, option in enumerate(opts)
                if option.rank == opts[0].rank
            ]
            y, c = min(placed)
            self._set(i, c, y)
            previous_bottom = max(r.bottom for r in self.rects[i])

    def _start_y(self, i: int, option: _Option, previous_bottom: float) -> float:
        top_offset = min(r.top for r in option.rects)
        y = max(self.top - top_offset, previous_bottom - top_offset)
        # Below the cut line.
        for r in option.rects:
            wall = self.wall0 + self.wall_slope * (self.xs[i] + r.right)
            y = max(y, wall - r.top)
        if i == 0:
            return y
        y = max(y, self.ys[i - 1] + MOVE_EPS)
        p, x = self._ref(i - 1), self.xs[i]
        spans = [carried_shadow(p, x, corners(r)) for r in option.rects[LABELS]] + [
            shadow(p, x, corners(r)) for r in self.rects[i - 1][LABELS]
        ]
        forbidden = sorted(s for s in spans if s is not None)
        for a, b in forbidden:  # by start: one pass pushes past them all
            if a <= y <= b:
                y = b + MARGIN
        return y

    # --- Validity of event i at (option, y), everything else fixed

    def _zone_jump(self, rects: tuple[Rect, ...]) -> float:
        jump = 0.0
        for r in rects:
            if r.left < 0 or r.right > self.width:
                return math.inf
            wall = self.wall0 + self.wall_slope * r.right
            jump = max(jump, self.top - r.top, wall - r.top)
        return jump

    def _overlap_jump(self, i: int, rects: tuple[Rect, ...]) -> float:
        top = min(r.top for r in rects)
        bottom = max(r.bottom for r in rects)
        jump = 0.0
        for j in sorted(self.event_index.near(top, bottom)):
            if j == i:
                continue
            for other in self.rects[j]:
                if other.bottom < top or other.top > bottom:
                    continue
                for r in rects:
                    if r.overlaps(other):
                        jump = max(jump, other.bottom - r.top)
                        self._blockers.add(j)
        return jump

    def _lines_clear(self, i: int, rects: tuple[Rect, ...], ref: Pt) -> bool:
        n = len(self.xs)
        own: list[tuple[int, Pt, Pt]] = []  # (other end index, segment)
        if i > 0:
            own.append((i - 1, self._ref(i - 1), ref))
        if i < n - 1:
            own.append((i + 1, ref, self._ref(i + 1)))
        if len(own) == 2:
            (_, a, b), (_, c, d) = own
            if segments_cross(a, b, c, d):
                return False
        for label in rects[LABELS]:
            if any(segment_hits_rect(p, q, label) for _, p, q in own):
                return False  # its own lines through its chord label
        # Everything that moves fits in this box: a fixed segment or box
        # outside it cannot be hit (cheap rejection of most of the page).
        moving = bounding([ref, *(p for _, a, b in own for p in (a, b))], rects)
        return self._segments_clear(i, rects, own, moving) and self._boxes_clear(
            i, own, moving
        )

    def _segments_clear(
        self,
        i: int,
        rects: tuple[Rect, ...],
        own: list[tuple[int, Pt, Pt]],
        moving: Rect,
    ) -> bool:
        """Fixed segments against the moving boxes and segments."""
        xs, ys = self.xs, self.ys
        for k in sorted(self.line_index.near(moving.top, moving.bottom)):
            if k in (i - 1, i):
                continue  # the two segments that move
            x0, x1, y0, y1 = xs[k], xs[k + 1], ys[k], ys[k + 1]
            if (
                max(y0, y1) < moving.top
                or min(y0, y1) > moving.bottom
                or max(x0, x1) < moving.left
                or min(x0, x1) > moving.right
            ):
                continue
            a, b = (x0, y0), (x1, y1)
            if any(segment_hits_rect(a, b, r) for r in rects) or any(
                segments_cross(p, q, a, b) for _, p, q in own
            ):
                self._blockers.update((k, k + 1))
                return False
        return True

    def _boxes_clear(self, i: int, own: list[tuple[int, Pt, Pt]], moving: Rect) -> bool:
        """Moving segments against fixed boxes, but their own far end's
        glyph."""
        for j in sorted(self.event_index.near(moving.top, moving.bottom)):
            if j == i:
                continue
            for k, r in enumerate(self.rects[j]):
                if moving.apart(r):
                    continue
                if any(
                    (j != end or k >= LABELS.start) and segment_hits_rect(p, q, r)
                    for end, p, q in own
                ):
                    self._blockers.add(j)
                    return False
        return True

    def _conflict(self, i: int, option: _Option, y: float) -> float | None:
        """None if event i fits at (option, y); else how far down to look
        next, math.inf if lower cannot help."""
        if self.max_rise is not None and i > 0 and y < self.ys[i - 1] - self.max_rise:
            return self.ys[i - 1] - self.max_rise - y
        rects = self._rects_at(i, option, y)
        jump = self._zone_jump(rects)
        if jump != 0:
            return jump
        jump = self._overlap_jump(i, rects)
        if jump > 0:
            return jump
        return None if self._lines_clear(i, rects, (self.xs[i], y)) else self.step

    # --- Sweep

    def raise_event(self, i: int) -> bool:
        """Move event i as high as it stays valid, by at most
        `self.max_move`. True if it moved.

        A failed attempt records the events that blocked it (a box it
        overlapped, or an end of a line it crossed), plus its two
        neighbours, which fix its own lines. If none of them has moved
        since, every height tried fails the same way: skip the attempt."""
        blockers = self._blocked_by[i]
        if blockers is not None and all(
            self._moved_at[j] < self._tried_at[i] for j in blockers
        ):
            return False
        self._clock += 1
        self._tried_at[i] = self._clock
        self._blockers = {j for j in (i - 1, i + 1) if 0 <= j < len(self.xs)}
        moved = self._raise(i)
        if moved:
            self._clock += 1
            self._moved_at[i] = self._clock
            self._blocked_by[i] = None
        else:
            self._blocked_by[i] = self._blockers
        return moved

    def first_below(self, bottom: float) -> int | None:
        """First event with a box below `bottom`, if any."""
        for i, rects in enumerate(self.rects):
            if max(r.bottom for r in rects) > bottom:
                return i
        return None

    def forget_blockers(self) -> None:
        """Retry everything, e.g. when the move limit changes."""
        self._blocked_by = [None] * len(self.xs)

    def _raise(self, i: int) -> bool:
        """Move event i to the highest height no obstacle forbids, over all
        its options (earlier options win ties)."""
        current = self.ys[i]
        window_top = self.top if self.max_move is None else current - self.max_move
        target = self._target(i, window_top)
        if target is None:
            return False
        self._set(i, target[1], target[0])
        return True

    def _target(self, i: int, window_top: float) -> tuple[float, int] | None:
        """Highest valid (y, option) for event i in [window_top, its y),
        or None. Records blockers in `_blockers`."""
        current = self.ys[i]
        if self.max_rise is not None and i > 0:
            window_top = max(window_top, self.ys[i - 1] - self.max_rise)
        extra: list[list[_Interval]] = [[] for _ in self.options[i]]
        for _ in range(MAX_RETRIES):
            # A less preferred glyph (a lying rest) only if it lets the
            # event go `fallback_gain` higher.
            best: tuple[float, int] | None = None
            best_score = math.inf
            for c, option in enumerate(self.options[i]):
                y = self._highest(i, option, window_top, current, extra[c])
                score = math.inf if y is None else y + option.rank * self.fallback_gain
                if y is not None and score < best_score - MOVE_EPS:
                    best, best_score = (y, c), score
            if best is None:
                return None
            here = self.options[i][self.choice[i]].rank * self.fallback_gain
            if best_score > current + here - self.step:
                return None  # a worse glyph that does not gain enough
            y, c = best
            # Safety net: the exact tests have the last word.
            if self._conflict(i, self.options[i][c], y) is None:
                return best
            extra[c].append((y - MOVE_EPS, y + self.step, ()))
        return None

    def compact_by_room(self, cap: float | None, deadline: float) -> None:
        """Raise first the airiest events, those farthest below the event
        before them, by at most `cap` at a time, until everything fits (or
        nothing can move).

        Events already close to the previous one are left alone, so the
        space ends up spread over the page. An event that cannot move waits
        until one of its blockers moves."""
        n = len(self.xs)
        version = [0] * n
        dependents: dict[int, set[int]] = {}

        def gap(i: int) -> float:
            return self.ys[i] - self.ys[i - 1] if i > 0 else 0.0

        queue = [(-gap(i), i, 0) for i in range(1, n)]
        heapq.heapify(queue)

        def push(i: int) -> None:
            if 0 < i < n:
                version[i] += 1
                heapq.heappush(queue, (-gap(i), i, version[i]))

        while queue and not self.fits and time.monotonic() < deadline:
            _, i, v = heapq.heappop(queue)
            if v != version[i]:
                continue
            self._blockers = {j for j in (i - 1, i + 1) if 0 <= j < n}
            window_top = self.top if cap is None else self.ys[i] - cap
            target = self._target(i, window_top)
            if target is None:
                for j in self._blockers:
                    dependents.setdefault(j, set()).add(i)
                continue
            self._set(i, target[1], target[0])
            for j in (i, i + 1, *dependents.pop(i, ())):
                push(j)

    def _highest(
        self,
        i: int,
        option: _Option,
        window_top: float,
        current: float,
        extra: list[_Interval],
    ) -> float | None:
        """Highest y in [window_top, current) where event i, with `option`,
        is in no forbidden interval; None if there is none."""
        x = self.xs[i]
        own = [r.shifted(x, 0.0) for r in option.rects]
        if any(r.left < 0 or r.right > self.width for r in own):
            return None
        lowest = window_top
        for r in own:
            wall = self.wall0 + self.wall_slope * r.right
            lowest = max(lowest, self.top - r.top, wall - r.top)
        if lowest > current - self.step:
            return None
        intervals = [*self._forbidden(i, own, lowest, current), *extra]
        intervals.sort(key=lambda iv: iv[0])
        y = lowest
        for a, b, _ in intervals:
            if a > y:
                break
            if b >= y:
                y = b + MARGIN
        for a, b, blockers in intervals:
            if a < current and b > lowest:
                self._blockers.update(blockers)
        # A gain under one step is not worth a move: neighbours would then
        # creep up by tiny amounts, sweep after sweep.
        return y if y <= current - self.step else None

    def _forbidden(
        self, i: int, own: list[Rect], lowest: float, current: float
    ) -> list[_Interval]:
        """Heights forbidden to event i (boxes `own` at y = 0), each with
        the events whose objects forbid it. Only objects near the search
        window are looked at."""
        n = len(self.xs)
        x = self.xs[i]
        links: list[tuple[int, Pt]] = []
        if i > 0:
            links.append((i - 1, self._ref(i - 1)))
        if i < n - 1:
            links.append((i + 1, self._ref(i + 1)))
        region = bounding(
            [(x, lowest), (x, current), *(p for _, p in links)],
            tuple(r.shifted(0.0, y) for r in own for y in (lowest, current)),
        )
        carried: list[_Interval] = []
        for r in own[LABELS]:  # its own lines through its chord label
            label = corners(r.shifted(-x, 0.0))
            for end, p in links:
                span = carried_shadow(p, x, label)
                if span is not None:
                    carried.append((*span, (end,)))
        return [
            *carried,
            *self._forbidden_by_boxes(i, own, links, region),
            *self._forbidden_by_lines(i, own, links, region),
        ]

    def _forbidden_by_boxes(
        self, i: int, own: list[Rect], links: list[tuple[int, Pt]], region: Rect
    ) -> list[_Interval]:
        """Other boxes against the event's boxes and lines."""
        x = self.xs[i]
        result: list[_Interval] = []
        for j in sorted(self.event_index.near(region.top, region.bottom)):
            if j == i:
                continue
            for k, o in enumerate(self.rects[j]):
                if region.apart(o):
                    continue
                for r in own:
                    if r.left < o.right - EPS and o.left < r.right - EPS:
                        result.append((o.top - r.bottom, o.bottom - r.top, (j,)))
                for end, p in links:
                    if j != end or k >= LABELS.start:
                        span = shadow(p, x, corners(o))
                        if span is not None:
                            result.append((*span, (j,)))
        return result

    def _forbidden_by_lines(
        self, i: int, own: list[Rect], links: list[tuple[int, Pt]], region: Rect
    ) -> list[_Interval]:
        """Other lines against the event's boxes and lines."""
        x = self.xs[i]
        result: list[_Interval] = []
        xs, ys = self.xs, self.ys
        for k in sorted(self.line_index.near(region.top, region.bottom)):
            if k in (i - 1, i):
                continue
            x0, x1, y0, y1 = xs[k], xs[k + 1], ys[k], ys[k + 1]
            if (
                max(y0, y1) < region.top
                or min(y0, y1) > region.bottom
                or max(x0, x1) < region.left
                or min(x0, x1) > region.right
            ):
                continue
            a, b = (x0, y0), (x1, y1)
            for r in own:
                span = strip_yrange(a, b, r.left, r.right)
                if span is not None:
                    result.append((span[0] - r.bottom, span[1] - r.top, (k, k + 1)))
            for end, p in links:
                if end in (k, k + 1):
                    continue  # shares its end: checked by the safety net
                span = shadow(p, x, [a, b])
                if span is not None:
                    result.append((*span, (k, k + 1)))
        return result

    def sweep(self) -> bool:
        """Raise each event. When no event moves on its own any more, try
        whole blocks from each measure start: up to the end, else the
        phrase, else the measure."""
        moved = False
        for i in range(len(self.xs)):
            moved |= self.raise_event(i)
        if moved:
            return True
        for i, ends in self.block_ends.items():
            for end in ends:
                if self.raise_block(i, end):
                    moved = True
                    break
        return moved

    # --- Blocks

    def raise_block(self, lo: int, hi: int) -> bool:
        """Move events lo..hi-1 up together, as high as the layout stays
        valid, their first event at most `block_rise` above the previous
        one. Inside the block nothing changes, so only what links it to
        the rest is checked. True if it moved."""
        if lo == 0:
            return False
        rise = self.block_rise
        if self.max_rise is not None:
            rise = min(rise, self.max_rise)
        dy = self.ys[lo - 1] - rise - self.ys[lo]
        dy = max(
            dy, self.top - min(r.top for j in range(lo, hi) for r in self.rects[j])
        )
        while dy < -MOVE_EPS:
            jump = self._block_conflict(lo, hi, dy)
            if jump is None:
                for j in range(lo, hi):
                    self._set(j, self.choice[j], self.ys[j] + dy)
                    self._clock += 1
                    self._moved_at[j] = self._clock
                    self._blocked_by[j] = None
                return True
            if math.isinf(jump):
                return False
            dy += max(jump, self.step / 10)
        return False

    def _block_conflict(self, lo: int, hi: int, dy: float) -> float | None:
        """None if the block lo..hi-1 fits moved by dy; else how far down
        to look next."""
        block = _Block(self, lo, hi, dy)
        jump = self._zone_jump(tuple(r for _, _, r in block.rects))
        if jump != 0:
            return jump
        jump = block.overlap_jump()
        if jump > 0:
            return jump
        return None if block.lines_clear() else self.step


def lay_out(score: Score, sheet: Sheet, style: Style | None = None) -> Layout:
    style = style or Style()
    space, pad = to_mm(style.staff_space), to_mm(style.padding)
    labels = _labels_by_event(score)
    xs = _abscissae(score.melody, sheet)
    options = [
        _options(event, labels.get(i), space, pad, style)
        for i, event in enumerate(score.melody)
    ]
    compactor = _Compactor(sheet, style, xs, options)
    compactor.block_ends = _block_ends(score, style.phrase)
    page_bottom = to_mm(sheet.page.height) - to_mm(style.footer)
    compactor.bottom = page_bottom
    compactor.start()
    deadline = time.monotonic() + style.time_limit
    if style.room_first:
        compactor.compact_by_room(_mm_or_none(style.max_move), deadline)
    hard_rise = compactor.max_rise
    approach = -to_mm(style.approach_drop)
    phases = [
        # Travel: from the stacked start, each event goes up as far as it
        # can while staying below the previous one.
        (None, approach if hard_rise is None else min(approach, hard_rise)),
        (_mm_or_none(style.max_move), hard_rise),
        (None, hard_rise),
    ]
    # Compacting further than the page is pointless, and space helps
    # reading: stop as soon as everything fits.
    fits = compactor.fits
    for max_move, max_rise in phases:
        if fits:
            break
        compactor.max_move, compactor.max_rise = max_move, max_rise
        compactor.forget_blockers()
        while not fits and time.monotonic() < deadline and compactor.sweep():
            fits = compactor.fits
    if time.monotonic() >= deadline:
        log.info("layout: time limit reached, keeping the current layout")

    if style.anneal is not None:
        _anneal(compactor, sheet, style, page_bottom)

    i = compactor.first_below(page_bottom)
    if i is not None:
        raise LayoutError(
            f"event {i + 1} of {len(score.melody)} ({_describe(score.melody[i])}) "
            "does not fit on the page"
        )

    placed: list[Placed] = []
    chord_labels: list[ChordLabel] = []
    for i, event in enumerate(score.melody):
        option = options[i][compactor.choice[i]]
        x, y = xs[i], compactor.ys[i]
        placed.append(Placed(event, option.symbol, Q_(x, mm), Q_(y, mm)))
        chord = labels.get(i)
        if chord is not None and option.label_origin is not None:
            lx, ly = option.label_origin
            chord_labels.append(
                ChordLabel(chord.symbol, Q_(x + lx, mm), Q_(y + ly, mm))
            )
    label_boxes = [
        ink_box(label.text, style.chord_font).shifted(to_mm(label.x), to_mm(label.y))
        for label in chord_labels
    ]
    bars = bar_lines(score, placed, space, label_boxes)
    notes = annotations(
        score,
        sheet,
        placed,
        chord_labels,
        style.chord_font,
        bars,
        space,
        to_mm(style.header),
    )
    return Layout(
        sheet, style.staff_space, placed, chord_labels, style.chord_font, bars, notes
    )


def _anneal(c: _Compactor, sheet: Sheet, style: Style, page_bottom: float) -> None:
    """Refine the compacted layout by simulated annealing (`anneal`)."""
    assert style.anneal is not None
    measures = [(i, min(ends)) for i, ends in c.block_ends.items()]
    annealer = Annealer(
        c.xs,
        [[o.rects for o in opts] for opts in c.options],
        [[float(o.rank) for o in opts] for opts in c.options],
        c.ys,
        c.choice,
        top=c.top,
        bottom=page_bottom,
        width=c.width,
        wall=(c.wall0, c.wall_slope),
        measures=measures,
        energy=style.energy,
        max_rise=c.max_rise,
    )
    annealer.run(style.anneal)
    for i in range(len(c.xs)):
        c._set(i, annealer.choice[i], annealer.ys[i])
    crossings = annealer.violations()
    if crossings:
        log.warning("layout: %d crossings left, to fit on the page", crossings)


class _Block:
    """Events lo..hi-1 of a compactor, moved up together by dy (< 0), and
    the two links (lines) that join them to the rest."""

    def __init__(self, c: _Compactor, lo: int, hi: int, dy: float) -> None:
        self.c, self.lo, self.hi = c, lo, hi
        n = len(c.xs)
        self.rects = [
            (j, k, r.shifted(0.0, dy))
            for j in range(lo, hi)
            for k, r in enumerate(c.rects[j])
        ]
        """(event, index in its boxes, box)."""
        self.box = bounding([], tuple(r for _, _, r in self.rects))
        pts = [(c.xs[j], c.ys[j] + dy) for j in range(lo, hi)]
        self.segments = list(itertools.pairwise(pts))
        self.links: list[tuple[int, Pt, Pt]] = [(lo - 1, c._ref(lo - 1), pts[0])]
        if hi < n:
            self.links.append((hi, pts[-1], c._ref(hi)))
        ends = [p for _, a, b in self.links for p in (a, b)]
        self.moving = bounding(ends, (self.box,))
        self.outside = [j for j in range(n) if j < lo or j >= hi]

    def overlap_jump(self) -> float:
        jump = 0.0
        for j in self.outside:
            for other in self.c.rects[j]:
                if self.box.apart(other):
                    continue
                for _, _, r in self.rects:
                    if r.overlaps(other):
                        jump = max(jump, other.bottom - r.top)
        return jump

    def lines_clear(self) -> bool:
        return not (
            self._outside_lines_hit()
            or self._lines_hit_outside_boxes()
            or self._links_hit_inside()
        )

    def _outside_lines_hit(self) -> bool:
        """Outside lines against the block's boxes, lines and links."""
        c = self.c
        for k in range(len(c.xs) - 1):
            if self.lo - 1 <= k < self.hi:
                continue  # inside, or a link
            a, b = c._ref(k), c._ref(k + 1)
            if self.moving.apart(bounding([a, b])):
                continue
            if (
                any(segment_hits_rect(a, b, r) for _, _, r in self.rects)
                or any(segments_cross(p, q, a, b) for p, q in self.segments)
                or any(segments_cross(p, q, a, b) for _, p, q in self.links)
            ):
                return True
        return False

    def _lines_hit_outside_boxes(self) -> bool:
        """The block's lines and links against outside boxes."""
        for j in self.outside:
            for k, r in enumerate(self.c.rects[j]):
                if self.moving.apart(r):
                    continue
                if any(segment_hits_rect(p, q, r) for p, q in self.segments) or any(
                    (j != end or k >= LABELS.start) and segment_hits_rect(p, q, r)
                    for end, p, q in self.links
                ):
                    return True
        return False

    def _links_hit_inside(self) -> bool:
        """Links against the inside of the block, and each other."""
        for end, p, q in self.links:
            near = self.lo if end == self.lo - 1 else self.hi - 1
            if any(
                (j != near or k >= LABELS.start) and segment_hits_rect(p, q, r)
                for j, k, r in self.rects
            ):
                return True
            if any(segments_cross(p, q, a, b) for a, b in self.segments):
                return True
        if len(self.links) == 2:
            (_, a, b), (_, c, d) = self.links
            return segments_cross(a, b, c, d)
        return False


def _block_ends(score: Score, phrase: int) -> dict[int, list[int]]:
    """Event index starting each measure -> ends of the blocks from there
    (score, phrase, measure; distinct, longest first)."""
    offsets = score.offsets()
    end = score.duration
    bars = score.bars or [Fraction(4 * k) for k in range(int(end // 4) + 1)]
    firsts: list[int] = []
    for bar in bars:
        i = bisect.bisect_left(offsets, bar)
        if i < len(offsets) and (not firsts or firsts[-1] != i):
            firsts.append(i)
    n = len(offsets)
    result: dict[int, list[int]] = {}
    for m, i in enumerate(firsts):
        ends = [n]
        for count in (phrase, 1):
            e = firsts[m + count] if m + count < len(firsts) else n
            if e not in ends:
                ends.append(e)
        result[i] = ends
    return result


def _mm_or_none(length: Length | None) -> float | None:
    return None if length is None else to_mm(length)


def _describe(event: Event) -> str:
    match event:
        case Note():
            return event.pitch.name_with_octave
        case _:
            return type(event).__name__.lower()


def _labels_by_event(score: Score) -> dict[int, Chord]:
    """Chord to print next to each event index. A chord change that falls
    inside an event goes on that event, with a warning."""
    offsets = score.offsets()
    result: dict[int, Chord] = {}
    for change in score.chords:
        index = max(i for i, o in enumerate(offsets) if o <= change.offset)
        if offsets[index] != change.offset:
            log.warning(
                "chord %s changes inside a note (at %s): printed on that note",
                change.chord.symbol,
                change.offset,
            )
        result[index] = change.chord
    return result


def _abscissae(melody: list[Event], sheet: Sheet) -> list[float]:
    """x of each event: its string, or for a free event (a rest) halfway
    between the closest constrained events around it."""
    fixed: list[float | None] = []
    count = sheet.string_count()
    for event in melody:
        match event.constraint():
            case OnString(pitch):
                index = sheet.instrument.string_index(pitch) - sheet.shift
                if not 0 <= index < count:
                    raise LayoutError(
                        f"{pitch.name_with_octave} is not on the sheet "
                        f"(its {count} strings start at string {sheet.shift})"
                    )
                fixed.append(to_mm(sheet.string_x(index)))
            case Free():
                fixed.append(None)
    known = [i for i, x in enumerate(fixed) if x is not None]
    if not known:
        raise LayoutError("the melody has no notes")
    result: list[float] = []
    for i, x in enumerate(fixed):
        if x is not None:
            result.append(x)
            continue
        before = [fixed[j] for j in known if j < i]
        after = [fixed[j] for j in known if j > i]
        neighbours = [v for v in (before[-1:] + after[:1]) if v is not None]
        result.append(sum(neighbours) / len(neighbours))
    return result


def _options(
    event: Event, chord: Chord | None, space: float, pad: float, style: Style
) -> list[_Option]:
    """Every way to draw `event`: each glyph option, with its chord label
    on the right, then on the left."""
    result: list[_Option] = []
    for rank, symbol in enumerate(event.glyph_options()):
        b = bbox(symbol)
        box = Rect(b.left * space, b.top * space, b.right * space, b.bottom * space)
        padded = box.grown(pad)
        if chord is None:
            result.append(_Option(symbol, (padded,), None, rank))
            continue
        ink = ink_box(chord.symbol, style.chord_font)
        gap = to_mm(style.chord_gap)
        baseline = -(ink.top + ink.bottom) / 2  # centre the text on the head
        for origin_x in (
            box.right + gap - ink.left,  # right
            box.left - gap - ink.right,  # left
        ):
            label = ink.shifted(origin_x, baseline).grown(pad)
            result.append(_Option(symbol, (padded, label), (origin_x, baseline), rank))
    return result
