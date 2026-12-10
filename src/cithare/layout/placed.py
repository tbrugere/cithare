"""Result of the layout: events, chord labels and marks positioned on the
sheet."""

from dataclasses import dataclass, field

from cithare.glyphs.symbols import Symbol
from cithare.layout.instrument import Sheet
from cithare.layout.text import Font
from cithare.layout.units import Length
from cithare.music.score import Event, Sign


@dataclass(frozen=True)
class Placed:
    """An event as laid out on the sheet."""

    event: Event
    symbol: Symbol
    """The option the layout chose, among `event.glyph_options()`."""
    x: Length
    y: Length
    """Position of the symbol's reference point (see `cithare.glyphs.symbols`)."""


@dataclass(frozen=True)
class ChordLabel:
    text: str
    x: Length
    y: Length
    """Start of the text's baseline."""


@dataclass(frozen=True)
class BarLine:
    """A short line across the melody line (`cithare.layout.marks`)."""

    x: Length
    y: Length
    """Centre, on the melody line."""
    angle: float
    """Direction of the melody line there, in degrees, clockwise from the x
    axis: the bar line is drawn perpendicular to it."""
    repeat_start: bool = False
    """Drawn as a start repeat sign ‖: instead, dots towards what follows."""
    repeat_end: bool = False
    """Drawn as an end repeat sign :‖ instead (:‖: if both)."""


@dataclass(frozen=True)
class Annotation:
    """A red text next to an event: an ending number, a jump; with a segno
    or coda glyph after it (see `cithare.layout.marks.annotation_parts`)."""

    text: str
    """May be empty, for a bare sign."""
    x: Length
    y: Length
    """Start of the text's baseline."""
    sign: Sign | None = None


@dataclass(frozen=True)
class LegendEntry:
    """A line of the chord box."""

    chord: str
    note: str = ""
    """What the player must do for it, if anything: the melody strings,
    not on the instrument."""
    retune: tuple[str, str] | None = None
    """For a minor: the string to lower, before and after, drawn with an
    arrow between."""


@dataclass(frozen=True)
class Legend:
    """The chord box (`cithare.layout.legend`)."""

    entries: tuple[LegendEntry, ...]
    full: bool
    """With the notes, one chord a line; else the chords alone, in a row."""
    x: Length
    y: Length
    """Top left corner of the box."""


@dataclass(frozen=True)
class Layout:
    sheet: Sheet
    staff_space: Length
    """Size of the symbols: one staff space."""
    placed: list[Placed]
    """In melody order; consecutive ones are joined by a line."""
    labels: list[ChordLabel]
    chord_font: Font
    """The font the labels were measured with."""
    bars: list[BarLine] = field(default_factory=list[BarLine])
    """Bar lines and repeat signs."""
    annotations: list[Annotation] = field(default_factory=list[Annotation])
    legend: Legend | None = None
