"""Drawing glyph outlines with Cairo."""

import math
from enum import Enum, auto
from typing import assert_never

import cairo

from cithare.glyphs import ClosePath, Command, CurveTo, Glyph, LineTo, MoveTo


class Placement(Enum):
    ORIGIN = auto()
    """(x, y) is the glyph's font origin."""
    CENTER = auto()
    """(x, y) is the centre of the glyph's bounding box."""


def _path[S: cairo.Surface](cr: cairo.Context[S], outline: tuple[Command, ...]) -> None:
    for command in outline:
        match command:
            case MoveTo(p):
                cr.move_to(p.x, p.y)
            case LineTo(p):
                cr.line_to(p.x, p.y)
            case CurveTo(c1, c2, p):
                cr.curve_to(c1.x, c1.y, c2.x, c2.y, p.x, p.y)
            case ClosePath():
                cr.close_path()
            case _:
                assert_never(command)


def _reference(glyph: Glyph, place: Placement) -> tuple[float, float]:
    match place:
        case Placement.ORIGIN:
            return (0.0, 0.0)
        case Placement.CENTER:
            b = glyph.bbox
            return ((b.left + b.right) / 2, (b.top + b.bottom) / 2)
        case _:
            assert_never(place)


def draw[S: cairo.Surface](
    cr: cairo.Context[S],
    glyph: Glyph,
    x: float,
    y: float,
    size: float,
    place: Placement = Placement.ORIGIN,
    angle: float = 0.0,
) -> None:
    """Fill `glyph` with the current source.

    `size` is one staff space in the context's user units; `angle` is in
    degrees, clockwise (y points down), around the reference point.
    """
    rx, ry = _reference(glyph, place)
    cr.save()
    cr.translate(x, y)
    cr.rotate(math.radians(angle))
    cr.scale(size, size)
    cr.translate(-rx, -ry)
    cr.new_path()
    _path(cr, glyph.outline)
    cr.set_fill_rule(cairo.FILL_RULE_WINDING)
    cr.fill()
    cr.restore()
