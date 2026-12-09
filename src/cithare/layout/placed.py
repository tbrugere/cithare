"""Melody layout: from events to positioned symbols.

The algorithm itself (greedy, see docs/layout.md) is still to write.
"""

from dataclasses import dataclass

from cithare.glyphs.symbols import Symbol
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
