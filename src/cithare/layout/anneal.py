"""Simulated annealing of a melody layout, on a readability energy.

The energy (docs/layout.md), all lengths in millimetres:

- `overflow` per mm of the melody below the usable page: very high;
- minus `used` per mm of page height used, up to the usable bottom: space
  is welcome...
- plus `distance` per mm of melody line: ...but not at the price of long
  lines (`used` and `distance` are close, so filling the page does not
  pay for itself);
- `fallback_glyph` per step down an event's glyph preferences (a lying
  quarter rest rather than an upright one);
- `violation` per crossing: two lines, a line through a box (a line's
  own ends only through their chord labels), two boxes.
  High, but below `overflow`: a crossing is better than going off the
  page, so there is always an output.

Moves: an event, or sometimes a whole measure, goes up or down by a
random amount that shrinks with the temperature; or an event switches to
another of its options (label side, rest orientation). The header, the
cut line and the page sides stay hard limits. A move that lowers the
energy is kept; one that raises it by dE is kept with probability
exp(-dE / T), T going down geometrically.

Energy changes are computed locally: only what involves the moved events.
"""

import math
import random
from collections.abc import Iterable
from dataclasses import dataclass

from cithare.layout.geometry import (
    BandIndex,
    Pt,
    Rect,
    bounding,
    segment_hits_rect,
    segments_cross,
)

BAND = 10.0
"""Height of the bands of the spatial index, in mm."""


@dataclass(frozen=True)
class Energy:
    overflow: float = 1000.0
    """Per mm below the usable page."""
    violation: float = 200.0
    """Per crossing (two lines, a line through a box, two boxes)."""
    used: float = 1.0
    """Bonus per mm of page height used."""
    distance: float = 1.2
    """Per mm of melody line."""
    fallback_glyph: float = 30.0
    """Per step down an event's glyph preferences (a lying quarter rest
    rather than an upright one): worth 30 mm of line."""


@dataclass(frozen=True)
class Schedule:
    moves_per_event: int = 150
    """300 gave lines about 1 % shorter, in 1.5 times the time (2026-12-10)."""
    t_start: float = 5.0
    t_end: float = 0.02
    step_start: float = 8.0
    """Typical move (mm) at the start; it shrinks with the temperature."""
    step_end: float = 0.2
    option_move: float = 0.15
    """Share of moves that switch options."""
    measure_move: float = 0.15
    """Share of moves that shift a whole measure."""
    seed: int = 0


class Annealer:
    def __init__(
        self,
        xs: list[float],
        options: list[list[tuple[Rect, ...]]],
        ranks: list[list[float]],
        ys: list[float],
        choice: list[int],
        *,
        top: float,
        bottom: float,
        width: float,
        wall: tuple[float, float],
        measures: list[tuple[int, int]],
        energy: Energy,
        max_rise: float | None = None,
    ) -> None:
        """`options[i][c]`: boxes of option c of event i, relative to its
        reference point; `ranks[i][c]`: its glyph's rank in the event's
        preferences (0: preferred); `wall`: the cut line y = a + b x; `measures`:
        (first event, end) of each measure; `max_rise`: how far above the
        event before it an event may be, if limited."""
        self.xs, self.options, self.ranks = xs, options, ranks
        self.ys, self.choice = list(ys), list(choice)
        self.top, self.bottom, self.width = top, bottom, width
        self.wall = wall
        self.measures = [m for m in measures if m[1] - m[0] > 1]
        self.e = energy
        self.max_rise = max_rise
        self.n = len(xs)
        self.rects = [self._rects(i, self.choice[i], self.ys[i]) for i in range(self.n)]
        self.ebox = [bounding([], rects) for rects in self.rects]
        """Box around each event's boxes, for cheap rejections."""
        self.event_index = BandIndex(BAND)
        self.line_index = BandIndex(BAND)
        """Events (their boxes) and lines (by first event) by band."""
        for i in range(self.n):
            self._file(i)

    # --- Geometry of the state

    def _rects(self, i: int, c: int, y: float) -> tuple[Rect, ...]:
        return tuple(r.shifted(self.xs[i], y) for r in self.options[i][c])

    def _ref(self, i: int) -> Pt:
        return (self.xs[i], self.ys[i])

    def lowest_y(self, i: int, c: int) -> float | None:
        """Highest allowed y of event i with option c (header, cut line),
        or None if the option leaves the page sideways."""
        a, b = self.wall
        lowest = -math.inf
        for r in self.options[i][c]:
            left, right = r.left + self.xs[i], r.right + self.xs[i]
            if left < 0 or right > self.width:
                return None
            lowest = max(lowest, self.top - r.top, a + b * right - r.top)
        return lowest

    def height(self) -> float:
        return max(r.bottom for rects in self.rects for r in rects)

    # --- Energy

    def total(self) -> float:
        everyone = set(range(self.n))
        return self._page_energy(self.height()) + self._local(everyone)

    def _page_energy(self, h: float) -> float:
        over = max(0.0, h - self.bottom)
        return self.e.overflow * over - self.e.used * min(h, self.bottom)

    def _local(self, moved: set[int]) -> float:
        """Line lengths and violations that involve the `moved` events
        (each pair counted once)."""
        segs = sorted({k for i in moved for k in (i - 1, i) if 0 <= k < self.n - 1})
        length = sum(math.dist(self._ref(k), self._ref(k + 1)) for k in segs)
        fallback = sum(self.ranks[i][self.choice[i]] for i in moved)
        return (
            self.e.distance * length
            + self.e.fallback_glyph * fallback
            + self.e.violation * self._violations(moved, segs)
        )

    def _violations(self, moved: set[int], segs: list[int]) -> int:
        region = bounding(
            [p for k in segs for p in (self._ref(k), self._ref(k + 1))],
            tuple(self.ebox[i] for i in moved),
        )
        near = sorted(
            j
            for j in self.event_index.near(region.top, region.bottom)
            if not region.apart(self.ebox[j])
        )
        lines = sorted(
            k
            for k in self.line_index.near(region.top, region.bottom)
            if self._near_line(k, region)
        )
        return (
            self._box_overlaps(moved, near)
            + self._line_crossings(segs, lines)
            + self._lines_through_boxes(moved, segs, near, lines)
            + self._lines_through_own_labels(segs)
        )

    def _near_line(self, k: int, region: Rect) -> bool:
        x0, x1, y0, y1 = self.xs[k], self.xs[k + 1], self.ys[k], self.ys[k + 1]
        return not (
            max(y0, y1) < region.top
            or min(y0, y1) > region.bottom
            or max(x0, x1) < region.left
            or min(x0, x1) > region.right
        )

    def _box_overlaps(self, moved: set[int], near: list[int]) -> int:
        count = 0
        for i in moved:
            for j in near:
                if j == i or (j in moved and j < i) or self.ebox[i].apart(self.ebox[j]):
                    continue
                count += sum(
                    r.overlaps(o) for r in self.rects[i] for o in self.rects[j]
                )
        return count

    def _extent(self, k: int) -> tuple[float, float, float, float]:
        """Box of line k: left, top, right, bottom."""
        x0, x1, y0, y1 = self.xs[k], self.xs[k + 1], self.ys[k], self.ys[k + 1]
        return min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)

    def _line_crossings(self, segs: list[int], lines: list[int]) -> int:
        """Moving lines against lines near them (not sharing an end)."""
        count = 0
        moving = set(segs)
        boxes = {s: self._extent(s) for s in segs}
        for k in lines:
            kl, kt, kr, kb = self._extent(k)
            a, b = self._ref(k), self._ref(k + 1)
            for s in segs:
                if abs(s - k) <= 1 or (k in moving and k < s):
                    continue
                sl, st, sr, sb = boxes[s]
                if sr < kl or kr < sl or sb < kt or kb < st:
                    continue
                count += segments_cross(a, b, self._ref(s), self._ref(s + 1))
        return count

    def _lines_through_boxes(
        self, moved: set[int], segs: list[int], near: list[int], lines: list[int]
    ) -> int:
        """Lines near the moved boxes against them, and the moving lines
        against the other boxes near them (never a line's own ends)."""
        count = 0
        for k in lines:
            count += self._hits(k, (i for i in moved if i not in (k, k + 1)))
        for s in segs:
            count += self._hits(
                s, (j for j in near if j not in (s, s + 1) and j not in moved)
            )
        return count

    def _lines_through_own_labels(self, segs: list[int]) -> int:
        """Lines against the chord labels of their own two ends (only
        their glyphs may touch)."""
        count = 0
        for s in segs:
            a, b = self._ref(s), self._ref(s + 1)
            for j in (s, s + 1):
                count += sum(segment_hits_rect(a, b, r) for r in self.rects[j][1:])
        return count

    def _hits(self, k: int, events: Iterable[int]) -> int:
        """Boxes of `events` that line k passes through."""
        left, top, right, bottom = self._extent(k)
        a, b = self._ref(k), self._ref(k + 1)
        count = 0
        for j in events:
            e = self.ebox[j]
            if e.right < left or right < e.left or e.bottom < top or bottom < e.top:
                continue
            count += sum(segment_hits_rect(a, b, r) for r in self.rects[j])
        return count

    def violations(self) -> int:
        everyone = set(range(self.n))
        return self._violations(everyone, list(range(self.n - 1)))

    # --- Annealing

    def run(self, schedule: Schedule) -> None:
        rng = random.Random(schedule.seed)
        moves = schedule.moves_per_event * self.n
        h = self.height()
        for m in range(moves):
            f = m / max(1, moves - 1)
            t = schedule.t_start * (schedule.t_end / schedule.t_start) ** f
            step = schedule.step_start * (schedule.step_end / schedule.step_start) ** f
            h = self._try(rng, schedule, t, step, h)

    def _try(
        self, rng: random.Random, schedule: Schedule, t: float, step: float, h: float
    ) -> float:
        """One move: kept or undone. Returns the height after it."""
        roll = rng.random()
        if roll < schedule.measure_move and self.measures:
            lo, hi = rng.choice(self.measures)
            moved = set(range(lo, hi))
            dy = rng.gauss(0.0, step)
            new = {i: (self.choice[i], self.ys[i] + dy) for i in moved}
        else:
            i = rng.randrange(self.n)
            moved = {i}
            c = self.choice[i]
            if roll < schedule.measure_move + schedule.option_move:
                c = rng.randrange(len(self.options[i]))
            new = {i: (c, self.ys[i] + rng.gauss(0.0, step))}
        for i, (c, y) in new.items():
            lowest = self.lowest_y(i, c)
            if lowest is None or y < lowest:
                return h
        if self.max_rise is not None and not self._rises_ok(new):
            return h
        old = {
            i: (self.choice[i], self.ys[i], self.rects[i], self.ebox[i]) for i in moved
        }
        before = self._local(moved)
        for i, (c, y) in new.items():
            self.choice[i], self.ys[i] = c, y
            self.rects[i] = self._rects(i, c, y)
            self.ebox[i] = bounding([], self.rects[i])
        self._refile(moved)
        new_h = self._new_height(h, old, moved)
        delta = self._local(moved) - before
        delta += self._page_energy(new_h) - self._page_energy(h)
        if delta <= 0 or rng.random() < math.exp(-delta / t):
            return new_h
        for i, (c, y, rects, ebox) in old.items():
            self.choice[i], self.ys[i], self.rects[i], self.ebox[i] = c, y, rects, ebox
        self._refile(moved)
        return h

    def _rises_ok(self, new: dict[int, tuple[int, float]]) -> bool:
        """No event of `new` (event: option, y), nor the one after it,
        too far above the event before it."""
        assert self.max_rise is not None

        def y(i: int) -> float:
            return new[i][1] if i in new else self.ys[i]

        pairs = {(i - 1, i) for i in new if i > 0}
        pairs |= {(i, i + 1) for i in new if i < self.n - 1}
        return all(y(b) >= y(a) - self.max_rise for a, b in pairs)

    def _file(self, i: int) -> None:
        """File event i, and the line from it, in the band indexes."""
        self.event_index.put(i, self.ebox[i].top, self.ebox[i].bottom)
        if i < self.n - 1:
            y0, y1 = self.ys[i], self.ys[i + 1]
            self.line_index.put(i, min(y0, y1), max(y0, y1))

    def _refile(self, moved: set[int]) -> None:
        for i in moved | {i - 1 for i in moved if i > 0}:
            self._file(i)

    def _new_height(
        self,
        h: float,
        old: dict[int, tuple[int, float, tuple[Rect, ...], Rect]],
        moved: set[int],
    ) -> float:
        if any(ebox.bottom >= h - 1e-9 for _, _, _, ebox in old.values()):
            return self.height()  # the lowest event moved: look again
        return max(h, *(self.ebox[i].bottom for i in moved))


# Easter egg. Note de l'utilisateur, le 9 décembre 2026, en plein milieu
# des essais de mise en page : « je trouve cette session beaucoup plus drôle
# que ce que je pensais. J'avais oublié que les problèmes de layout c'était
# fun. Surtout quand je donne juste des idées et c'est toi qui implémentes. »
# Les idées de ce fichier (et de compact.py) sont les siennes : partir d'une
# mise en page valide, remonter des blocs, mémoriser les bloquants, s'arrêter
# dès que ça rentre, remonter d'abord les notes aérées, puis cette énergie.
