"""Instrument, page and sheet geometry.

The melody strings are vertical, chromatic, evenly spaced. Their feet line up
on a horizontal line; their tops end on the frame, horizontal over the lowest
strings, then sloping down to the right (higher strings are shorter). The
sheet slides under the strings with its bottom edge against the feet of the
strings, so the score's leftmost string fixes its position completely; the
frame then crosses the sheet along the cut line.

Page coordinates: origin at the top-left corner of the page, x to the right,
y down. Default values come from the example sheets (see
docs/exploratory_research/notation-cithare.md) until we measure an
instrument.
"""

import math
from dataclasses import dataclass, field

from cithare.layout.units import Q_, Angle, Length, degree, mm, to_mm
from cithare.music.score import Pitch, PitchClass


@dataclass(frozen=True)
class Point:
    x: Length
    y: Length


@dataclass(frozen=True)
class Instrument:
    lowest_note: Pitch = Pitch(60)  # C4
    """Pitch of the leftmost (longest) melody string. Octave to check."""
    string_spacing: Length = Q_(9.0, mm)
    strings: int = 25
    """Melody strings, chromatic from `lowest_note`."""
    frame_height: Length = Q_(477.0, mm)
    """From the feet of the strings to the frame's horizontal part: the
    length of the longest strings. (The default extends the slope seen on
    the example sheets, with no horizontal part: to measure.)"""
    slope_start: Length = Q_(0.0, mm)
    """Across the strings, from the lowest string to where the frame
    starts sloping."""
    wall_angle: Angle = Q_(57.0, degree)
    """Slope of the frame's sloping part, from the horizontal; it goes down
    to the right."""
    chords: tuple[PitchClass, ...] = tuple(
        PitchClass.parse(n) for n in ("C", "G", "D", "A", "E", "F")
    )
    """Roots of the major chord groups. Each also gives its minor chord by
    lowering its third a semitone, which then replaces the major one."""

    def string_index(self, pitch: Pitch) -> int:
        """Index of the string playing `pitch`, 0 being the lowest."""
        index = pitch.midi - self.lowest_note.midi
        if index < 0:
            raise ValueError(
                f"{pitch.name_with_octave} is below the instrument's lowest note "
                f"{self.lowest_note.name_with_octave}"
            )
        return index

    def string_length(self, index: int) -> Length:
        """From the foot of string `index` to the frame."""
        return self.frame_height - self.drop(index * self.string_spacing)

    def drop(self, from_lowest: Length) -> Length:
        """How much lower the frame is than its horizontal part, at
        `from_lowest` across the strings from the lowest one."""
        past = max(from_lowest - self.slope_start, Q_(0.0, mm))
        return past * math.tan(self.wall_angle.m_as("radian"))

    @property
    def highest_note(self) -> Pitch:
        return self.lowest_note + (self.strings - 1)


@dataclass(frozen=True)
class Page:
    width: Length = Q_(210.0, mm)
    height: Length = Q_(297.0, mm)
    first_string_x: Length = Q_(11.5, mm)
    """From the left edge to the score's leftmost string."""


@dataclass(frozen=True)
class Sheet:
    """A page placed on an instrument, its leftmost string playing
    `leftmost`."""

    instrument: Instrument = field(default_factory=Instrument)
    page: Page = field(default_factory=Page)
    leftmost: Pitch | None = None
    """Pitch of the score's leftmost string; the instrument's lowest note if
    None."""

    def __post_init__(self) -> None:
        if self.leftmost is not None:
            self.instrument.string_index(self.leftmost)  # raises if too low

    @property
    def shift(self) -> int:
        """Instrument strings left of the sheet's leftmost string."""
        if self.leftmost is None:
            return 0
        return self.instrument.string_index(self.leftmost)

    def string_x(self, index: int) -> Length:
        """Abscissa of the sheet's string `index`, 0 being the leftmost."""
        return self.page.first_string_x + index * self.instrument.string_spacing

    def note_x(self, pitch: Pitch) -> Length:
        """Abscissa of the string playing `pitch`."""
        return self.string_x(self.instrument.string_index(pitch) - self.shift)

    def string_count(self) -> int:
        """Number of strings on the sheet: those that fit on the page, and
        that the instrument has."""
        free = (self.page.width - self.page.first_string_x) / (
            self.instrument.string_spacing
        )
        on_page = math.floor(free.m_as("")) + 1
        return max(0, min(on_page, self.instrument.strings - self.shift))

    def _from_lowest(self, x: Length) -> Length:
        """Across the strings from the instrument's lowest one, at page
        abscissa `x`."""
        inst = self.instrument
        return x - self.page.first_string_x + self.shift * inst.string_spacing

    def wall_y(self, x: Length) -> Length:
        """Ordinate of the frame at abscissa `x` (extended beyond the strings,
        horizontal on the left, straight on the right)."""
        inst = self.instrument
        return self.page.height - inst.frame_height + inst.drop(self._from_lowest(x))

    def wall_mm(self) -> tuple[float, float, float]:
        """The frame as y = max(flat, a + b x), in mm: (flat, a, b)."""
        inst = self.instrument
        flat = to_mm(self.page.height - inst.frame_height)
        b = math.tan(inst.wall_angle.m_as("radian"))
        a = flat - b * to_mm(
            self.page.first_string_x
            - self.shift * inst.string_spacing
            + inst.slope_start
        )
        return flat, a, b

    def cut_line(self) -> tuple[Point, ...] | None:
        """The part of the frame that crosses the page, from left to right
        (a horizontal part, then a sloping one, or either alone), or None if
        the whole page lies below the frame."""
        width, height = to_mm(self.page.width), to_mm(self.page.height)
        flat, a, b = self.wall_mm()
        xs = {0.0, width}
        if b > 0:
            knee = (flat - a) / b
            # The knee, and where the slope crosses the top and the bottom.
            xs |= {knee, *(x for x in (-a / b, (height - a) / b) if x >= knee)}
        eps = 1e-9
        points: list[tuple[float, float]] = []
        for x in sorted(x for x in xs if -eps <= x <= width + eps):
            y = max(flat, a + b * x)
            if -eps <= y <= height + eps and (not points or x - points[-1][0] > eps):
                points.append((x, y))
        if len(points) < 2:
            return None
        return tuple(Point(Q_(x, mm), Q_(y, mm)) for x, y in points)
