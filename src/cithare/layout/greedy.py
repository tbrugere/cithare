"""Greedy melody layout: each event takes the highest free position.

See docs/layout.md. Events are placed in melody order. When an event fits
nowhere (the previous ones closed every way down), the previous event is
moved down one staff space and the search resumes from there: a bounded
backtracking.

The x of a note is its string's; a rest sits halfway between its
neighbouring notes. For y, the search starts at the top of the usable
area, or at most `Style.max_rise` above the previous event, and goes down
until the event (one of its glyph options, with its chord label right or
left) fits:

- its boxes stay in the usable area: below the header, above the footer,
  inside the page, below the cut line;
- its boxes overlap no box placed so far;
- the line from the previous event crosses no line placed so far and no
  box but the previous event's own;
- no line placed so far crosses its boxes.

Computation is in millimetres with plain floats; the result is converted to
Pint quantities.
"""

import logging
import math
from dataclasses import dataclass, field

from cithare.glyphs.symbols import Symbol, bbox
from cithare.layout.geometry import Pt, Rect, segment_hits_rect, segments_cross
from cithare.layout.instrument import Sheet
from cithare.layout.placed import ChordLabel, Layout, Placed
from cithare.layout.text import Font, ink_box
from cithare.layout.units import Q_, Length, mm, to_mm
from cithare.music.score import Chord, Event, Free, Note, OnString, Score

log = logging.getLogger(__name__)


class LayoutError(ValueError):
    pass


BACKTRACK_BUDGET = 10
"""Backtracking steps allowed per event, before giving up."""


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
    """Resolution of the downward search."""
    max_rise: Length | None = Q_(3.3, mm)
    """How far above the previous event an event may go (1.5 staff spaces
    by default, as in the examples); None for no limit, which loses the
    reading order (docs/layout.md)."""


@dataclass(frozen=True)
class _Option:
    symbol: Symbol
    rects: tuple[Rect, ...]
    """Symbol box, then label box if any; relative to the reference point."""
    label_origin: Pt | None
    """Relative start of the label's baseline."""


class _Placer:
    """The search state: page limits in floats, and what is placed so far."""

    def __init__(self, sheet: Sheet, style: Style) -> None:
        self.style = style
        self.width = to_mm(sheet.page.width)
        self.top = to_mm(style.header)
        self.bottom = to_mm(sheet.page.height) - to_mm(style.footer)
        self.step = to_mm(style.step)
        self.max_rise = None if style.max_rise is None else to_mm(style.max_rise)
        self.wall0 = to_mm(sheet.wall_y(Q_(0.0, mm)))
        self.wall_slope = (to_mm(sheet.wall_y(sheet.page.width)) - self.wall0) / (
            self.width
        )
        self.rects: list[list[Rect]] = []
        """Boxes of each placed event, absolute."""
        self.refs: list[Pt] = []
        self.segments: list[tuple[Pt, Pt]] = []

    def place(
        self, x: float, options: list[_Option], lowest_start: float
    ) -> tuple[_Option, float] | None:
        """Highest (option, y) that fits at abscissa x, no higher than
        `lowest_start`, and record it."""
        y = max(self.top, lowest_start)
        if self.max_rise is not None and self.refs:
            y = max(y, self.refs[-1][1] - self.max_rise)
        while y <= self.bottom:
            best_jump = math.inf
            for option in options:
                rects = tuple(r.shifted(x, y) for r in option.rects)
                jump = self._conflict(rects, (x, y))
                if jump is None:
                    self._record(rects, (x, y))
                    return option, y
                best_jump = min(best_jump, jump)
            if math.isinf(best_jump):
                return None
            y += max(best_jump, self.step / 10)
        return None

    def undo(self) -> None:
        """Forget the last placed event."""
        self.rects.pop()
        self.refs.pop()
        if self.segments:
            self.segments.pop()

    def _record(self, rects: tuple[Rect, ...], ref: Pt) -> None:
        if self.refs:
            self.segments.append((self.refs[-1], ref))
        self.rects.append(list(rects))
        self.refs.append(ref)

    def _conflict(self, rects: tuple[Rect, ...], ref: Pt) -> float | None:
        """None if it fits; else how far down to try next, math.inf if
        moving down cannot help."""
        jump = self._zone_jump(rects)
        if jump != 0:
            return jump
        jump = self._overlap_jump(rects)
        if jump > 0:
            return jump
        return None if self._lines_clear(rects, ref) else self.step

    def _zone_jump(self, rects: tuple[Rect, ...]) -> float:
        jump = 0.0
        for r in rects:
            if r.left < 0 or r.right > self.width or r.bottom > self.bottom:
                return math.inf
            wall = self.wall0 + self.wall_slope * r.right
            jump = max(jump, self.top - r.top, wall - r.top)
        return jump

    def _overlap_jump(self, rects: tuple[Rect, ...]) -> float:
        jump = 0.0
        for placed_rects in self.rects:
            for other in placed_rects:
                for r in rects:
                    if r.overlaps(other):
                        jump = max(jump, other.bottom - r.top)
        return jump

    def _lines_clear(self, rects: tuple[Rect, ...], ref: Pt) -> bool:
        if self.refs:
            prev = self.refs[-1]
            if any(segments_cross(prev, ref, a, b) for a, b in self.segments):
                return False
            for others in self.rects[:-1]:
                if any(segment_hits_rect(prev, ref, r) for r in others):
                    return False
        return not any(
            segment_hits_rect(a, b, r) for a, b in self.segments for r in rects
        )


def lay_out(score: Score, sheet: Sheet, style: Style | None = None) -> Layout:
    style = style or Style()
    space, pad = to_mm(style.staff_space), to_mm(style.padding)
    labels = _labels_by_event(score)
    xs = _abscissae(score.melody, sheet)
    options = [
        _options(event, labels.get(i), space, pad, style)
        for i, event in enumerate(score.melody)
    ]
    placer = _Placer(sheet, style)
    chosen: list[tuple[_Option, float]] = []
    # Lowest start allowed for each event: raised when we backtrack over it.
    starts = [-math.inf] * len(score.melody)
    budget = BACKTRACK_BUDGET * len(score.melody)
    while len(chosen) < len(score.melody):
        index = len(chosen)
        found = placer.place(xs[index], options[index], starts[index])
        if found is not None:
            chosen.append(found)
            continue
        # Stuck: move the previous event down and try again.
        budget -= 1
        if index == 0 or budget <= 0:
            event = score.melody[index]
            raise LayoutError(
                f"event {index + 1} of {len(score.melody)} ({_describe(event)}) "
                "does not fit on the page"
            )
        starts[index] = -math.inf
        placer.undo()
        _, previous_y = chosen.pop()
        starts[index - 1] = previous_y + space

    placed: list[Placed] = []
    chord_labels: list[ChordLabel] = []
    for index, ((option, y), event, x) in enumerate(
        zip(chosen, score.melody, xs, strict=True)
    ):
        placed.append(Placed(event, option.symbol, Q_(x, mm), Q_(y, mm)))
        chord = labels.get(index)
        if chord is not None and option.label_origin is not None:
            lx, ly = option.label_origin
            chord_labels.append(
                ChordLabel(chord.symbol, Q_(x + lx, mm), Q_(y + ly, mm))
            )
    return Layout(sheet, style.staff_space, placed, chord_labels, style.chord_font)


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
    for symbol in event.glyph_options():
        b = bbox(symbol)
        box = Rect(b.left * space, b.top * space, b.right * space, b.bottom * space)
        padded = box.grown(pad)
        if chord is None:
            result.append(_Option(symbol, (padded,), None))
            continue
        ink = ink_box(chord.symbol, style.chord_font)
        gap = to_mm(style.chord_gap)
        baseline = -(ink.top + ink.bottom) / 2  # centre the text on the head
        for side in ("right", "left"):
            if side == "right":
                origin_x = box.right + gap - ink.left
            else:
                origin_x = box.left - gap - ink.right
            label = ink.shifted(origin_x, baseline).grown(pad)
            result.append(_Option(symbol, (padded, label), (origin_x, baseline)))
    return result
