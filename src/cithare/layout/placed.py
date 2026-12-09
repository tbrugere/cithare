"""Result of the layout: events and chord labels positioned on the sheet."""

from dataclasses import dataclass

from cithare.glyphs.symbols import Symbol
from cithare.layout.instrument import Sheet
from cithare.layout.text import Font
from cithare.layout.units import Length
from cithare.music.score import Event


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
class Layout:
    sheet: Sheet
    staff_space: Length
    """Size of the symbols: one staff space."""
    placed: list[Placed]
    """In melody order; consecutive ones are joined by a line."""
    labels: list[ChordLabel]
    chord_font: Font
    """The font the labels were measured with."""
