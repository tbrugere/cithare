"""Text fonts and measurement, shared by the layout and the renderer.

Cairo's "toy" text API for now; Pango later (docs/stack.md).
"""

from __future__ import annotations

from dataclasses import dataclass

import cairo

from cithare.layout.geometry import Rect


@dataclass(frozen=True)
class Font:
    family: str = "Helvetica"
    bold: bool = False
    size: float = 3.5
    """Em size, in the user units of the context (millimetres here)."""

    def apply[S: cairo.Surface](self, cr: cairo.Context[S]) -> None:
        weight = cairo.FONT_WEIGHT_BOLD if self.bold else cairo.FONT_WEIGHT_NORMAL
        cr.select_font_face(self.family, cairo.FONT_SLANT_NORMAL, weight)
        cr.set_font_size(self.size)


_MEASURE = cairo.Context(cairo.RecordingSurface(cairo.CONTENT_COLOR_ALPHA, None))


def ink_box(text: str, font: Font) -> Rect:
    """Box of the inked text, relative to the start of its baseline."""
    font.apply(_MEASURE)
    e = _MEASURE.text_extents(text)
    return Rect(e.x_bearing, e.y_bearing, e.x_bearing + e.width, e.y_bearing + e.height)
