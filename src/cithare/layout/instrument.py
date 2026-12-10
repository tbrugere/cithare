"""Instrument, page and sheet geometry.

The melody strings are vertical, chromatic, evenly spaced. Their feet line up
on a horizontal line; their tops end on a slanted wall that goes down to the
right (higher strings are shorter). The sheet slides under the strings with
its bottom edge against the feet of the strings, so the score's leftmost
string fixes its position completely; the wall then crosses the sheet along
the cut line.

Page coordinates: origin at the top-left corner of the page, x to the right,
y down. Default values come from the example sheets (see
docs/exploratory_research/notation-cithare.md) until we measure an
instrument.
"""

import math
from dataclasses import dataclass, field

from cithare.layout.units import Q_, Angle, Length, degree, mm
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
    wall_angle: Angle = Q_(57.0, degree)
    """Slope of the wall the strings end on, from the horizontal; the wall
    goes down to the right."""
    lowest_string_length: Length = Q_(477.0, mm)
    """From the foot of the lowest string to the wall."""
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
        """From the foot of string `index` to the wall."""
        drop = index * self.string_spacing * math.tan(self.wall_angle.m_as("radian"))
        return self.lowest_string_length - drop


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
        """Number of strings that fit on the page."""
        free = (self.page.width - self.page.first_string_x) / (
            self.instrument.string_spacing
        )
        return math.floor(free.m_as("")) + 1

    def wall_y(self, x: Length) -> Length:
        """Ordinate of the wall at abscissa `x` (extended beyond the strings
        as a straight line)."""
        inst = self.instrument
        from_lowest = x - self.page.first_string_x + self.shift * inst.string_spacing
        return (
            self.page.height
            - inst.lowest_string_length
            + from_lowest * math.tan(inst.wall_angle.m_as("radian"))
        )

    def cut_line(self) -> tuple[Point, Point] | None:
        """The part of the wall that crosses the page, from left to right,
        or None if the whole page lies below the wall."""
        width, height = self.page.width, self.page.height
        zero = Q_(0.0, mm)
        y_left = self.wall_y(zero)
        slope = (self.wall_y(width) - y_left) / width  # dy/dx, positive
        candidates = [
            Point(zero, y_left),
            Point(width, self.wall_y(width)),
            Point(-y_left / slope, zero),
            Point((height - y_left) / slope, height),
        ]
        eps = Q_(1e-9, mm)
        inside = sorted(
            (
                p
                for p in candidates
                if -eps <= p.x <= width + eps and -eps <= p.y <= height + eps
            ),
            key=lambda p: p.x.m_as(mm),
        )
        if len(inside) < 2 or inside[-1].x - inside[0].x < eps:
            return None
        return inside[0], inside[-1]
