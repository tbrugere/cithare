"""Drawable symbols: what an event looks like on the sheet.

Events (`cithare.music.score`) list the symbols they accept, by preference; the
layout picks one; this module knows how to measure and draw it. Symbols are
built from SMuFL glyphs (`cithare.glyphs.smufl`), plus a stem drawn as a line.
`draw_glyph` draws a single glyph.

Units: staff spaces, y down, relative to the symbol's reference point:
- a note's reference point is the centre of its head, where the string
  passes and where the lines joining notes attach;
- a rest's reference point is the centre of its glyph, which it is rotated
  around.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from enum import Enum, auto
from typing import assert_never

import cairo

from cithare.glyphs import smufl
from cithare.glyphs.smufl import (
    BBox,
    ClosePath,
    Command,
    CurveTo,
    Glyph,
    LineTo,
    MoveTo,
)

STEM_THICKNESS = 0.12  # Bravura's engraving default
DOT_GAP = 0.3  # between the head (or rest) and the first dot
DOT_SPACING = 0.7  # centre to centre, between two dots
DOT_DROP = 0.4  # dots sit lower right of the head, as in the examples
TUPLET_SCALE = 0.6  # tuplet numbers, smaller than in engraving: one per note
TUPLET_GAP = 0.2  # between the number and the stem (or the rest)


@dataclass(frozen=True)
class NoteSymbol:
    head: Glyph
    stem_length: float | None
    """From the head's stem anchor up; None for a whole note."""
    flag: Glyph | None = None
    dots: int = 0
    tuplet: int | None = None
    """Number of the tuplet the note is in (3 for a triplet), drawn small
    left of the stem's top: on every note of the tuplet, since the notes
    of a group may lie far apart on the sheet."""


@dataclass(frozen=True)
class RestSymbol:
    glyph: Glyph
    angle: float = 0.0
    """Degrees, clockwise."""
    dots: int = 0
    tuplet: int | None = None
    """As for a note, drawn above the rest."""


type Symbol = NoteSymbol | RestSymbol


DEFAULT_STEM = 2.5  # shorter than engraving's 3.5, as in the examples

WHOLE_NOTE = NoteSymbol(smufl.NOTEHEAD_WHOLE, stem_length=None)
HALF_NOTE = NoteSymbol(smufl.NOTEHEAD_HALF, DEFAULT_STEM)
QUARTER_NOTE = NoteSymbol(smufl.NOTEHEAD_BLACK, DEFAULT_STEM)
EIGHTH_NOTE = NoteSymbol(smufl.NOTEHEAD_BLACK, DEFAULT_STEM, smufl.FLAG_8TH_UP)
SIXTEENTH_NOTE = NoteSymbol(
    smufl.NOTEHEAD_BLACK, DEFAULT_STEM + 0.5, smufl.FLAG_16TH_UP
)

WHOLE_REST = RestSymbol(smufl.REST_WHOLE)
HALF_REST = RestSymbol(smufl.REST_HALF)
QUARTER_REST = RestSymbol(smufl.REST_QUARTER)
HORIZONTAL_QUARTER_REST = RestSymbol(smufl.REST_QUARTER, angle=90.0)
"""Lying quarter rest, used in the examples where space is short."""
EIGHTH_REST = RestSymbol(smufl.REST_8TH)
SIXTEENTH_REST = RestSymbol(smufl.REST_16TH)

NOTES: tuple[NoteSymbol, ...] = (
    WHOLE_NOTE,
    HALF_NOTE,
    QUARTER_NOTE,
    EIGHTH_NOTE,
    SIXTEENTH_NOTE,
)
RESTS: tuple[RestSymbol, ...] = (
    WHOLE_REST,
    HALF_REST,
    QUARTER_REST,
    HORIZONTAL_QUARTER_REST,
    EIGHTH_REST,
    SIXTEENTH_REST,
)


def dotted[T: (NoteSymbol, RestSymbol)](symbol: T, dots: int = 1) -> T:
    """`symbol` with `dots` augmentation dots."""
    return replace(symbol, dots=dots)


def with_tuplet[T: (NoteSymbol, RestSymbol)](symbol: T, number: int) -> T:
    """`symbol` marked as in a tuplet of `number` notes."""
    return replace(symbol, tuplet=number)


# --- Geometry


def _centre(g: Glyph) -> tuple[float, float]:
    return ((g.bbox.left + g.bbox.right) / 2, (g.bbox.top + g.bbox.bottom) / 2)


def _union(boxes: list[BBox]) -> BBox:
    return BBox(
        min(b.left for b in boxes),
        min(b.top for b in boxes),
        max(b.right for b in boxes),
        max(b.bottom for b in boxes),
    )


def _shift(b: BBox, dx: float, dy: float) -> BBox:
    return BBox(b.left + dx, b.top + dy, b.right + dx, b.bottom + dy)


def _rotate(b: BBox, angle: float) -> BBox:
    """Bounding box of `b` rotated by `angle` degrees around the origin."""
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    corners = [(x, y) for x in (b.left, b.right) for y in (b.top, b.bottom)]
    xs = [x * c - y * s for x, y in corners]
    ys = [x * s + y * c for x, y in corners]
    return BBox(min(xs), min(ys), max(xs), max(ys))


@dataclass(frozen=True)
class _NoteParts:
    """Positions of a note's parts, relative to the head centre."""

    head_origin: tuple[float, float]
    stem: tuple[float, float, float] | None  # x, y bottom, y top
    flag_origin: tuple[float, float] | None
    dots: list[tuple[float, float]]  # centres


def _note_parts(s: NoteSymbol) -> _NoteParts:
    cx, cy = _centre(s.head)
    head_origin = (-cx, -cy)
    stem = None
    flag_origin = None
    if s.stem_length is not None:
        anchor = s.head.anchors["stemUpSE"]
        x = anchor.x - cx - STEM_THICKNESS / 2
        y_bottom = anchor.y - cy
        y_top = y_bottom - s.stem_length
        stem = (x, y_bottom, y_top)
        if s.flag is not None:
            flag_origin = (x - STEM_THICKNESS / 2, y_top)
    dots = _dot_centres(s.head.bbox.right - cx, DOT_DROP, s.dots)
    return _NoteParts(head_origin, stem, flag_origin, dots)


def _dot_centres(right: float, y: float, n: int) -> list[tuple[float, float]]:
    """Centres of `n` dots right of an edge at abscissa `right`."""
    d = smufl.AUGMENTATION_DOT.bbox
    first = right + DOT_GAP + (d.right - d.left) / 2
    return [(first + i * DOT_SPACING, y) for i in range(n)]


def _dot_box(x: float, y: float) -> BBox:
    """Bounding box of a dot centred on (x, y)."""
    dx, dy = _centre(smufl.AUGMENTATION_DOT)
    return _shift(smufl.AUGMENTATION_DOT.bbox, x - dx, y - dy)


def _tuplet_glyphs(symbol: Symbol) -> list[tuple[Glyph, float, float]]:
    """The tuplet number's digits, each with its origin (relative to the
    reference point), drawn at `TUPLET_SCALE`."""
    if symbol.tuplet is None:
        return []
    digits = [smufl.TUPLET_DIGITS[int(d)] for d in str(symbol.tuplet)]
    k = TUPLET_SCALE
    width = sum(g.bbox.right - g.bbox.left for g in digits) * k
    top = min(g.bbox.top for g in digits) * k
    bottom = max(g.bbox.bottom for g in digits) * k
    match symbol:
        case NoteSymbol():
            parts = _note_parts(symbol)
            if parts.stem is not None:
                x, _, y_top = parts.stem
                right, y = x - STEM_THICKNESS / 2 - TUPLET_GAP, y_top - top
            else:  # whole note: above the head
                head = _shift(symbol.head.bbox, *parts.head_origin)
                right, y = width / 2, head.top - TUPLET_GAP - bottom
        case RestSymbol():
            box = _rotate(
                _shift(symbol.glyph.bbox, *(-c for c in _centre(symbol.glyph))),
                symbol.angle,
            )
            right, y = width / 2, box.top - TUPLET_GAP - bottom
        case _:
            assert_never(symbol)
    placed = []
    x = right - width
    for g in digits:
        placed.append((g, x - g.bbox.left * k, y))
        x += (g.bbox.right - g.bbox.left) * k
    return placed


def _tuplet_boxes(symbol: Symbol) -> list[BBox]:
    k = TUPLET_SCALE
    return [
        BBox(
            ox + g.bbox.left * k,
            oy + g.bbox.top * k,
            ox + g.bbox.right * k,
            oy + g.bbox.bottom * k,
        )
        for g, ox, oy in _tuplet_glyphs(symbol)
    ]


def bbox(symbol: Symbol) -> BBox:
    """Bounding box around the reference point, in staff spaces."""
    match symbol:
        case NoteSymbol():
            parts = _note_parts(symbol)
            boxes = [_shift(symbol.head.bbox, *parts.head_origin)]
            if parts.stem is not None:
                x, y_bottom, y_top = parts.stem
                half = STEM_THICKNESS / 2
                boxes.append(BBox(x - half, y_top, x + half, y_bottom))
            if parts.flag_origin is not None and symbol.flag is not None:
                boxes.append(_shift(symbol.flag.bbox, *parts.flag_origin))
            boxes.extend(_dot_box(x, y) for x, y in parts.dots)
            return _union([*boxes, *_tuplet_boxes(symbol)])
        case RestSymbol():
            cx, cy = _centre(symbol.glyph)
            box = _rotate(_shift(symbol.glyph.bbox, -cx, -cy), symbol.angle)
            dots = _dot_centres(box.right, 0.0, symbol.dots)
            dot_boxes = [_dot_box(x, y) for x, y in dots]
            return _union([box, *dot_boxes, *_tuplet_boxes(symbol)])
        case _:
            assert_never(symbol)


def core_bbox(symbol: Symbol) -> BBox:
    """Box of the part the melody line meets: a note's head (not its stem,
    flag or dots), a rest's glyph. In staff spaces, around the reference
    point."""
    match symbol:
        case NoteSymbol():
            cx, cy = _centre(symbol.head)
            return _shift(symbol.head.bbox, -cx, -cy)
        case RestSymbol():
            return bbox(replace(symbol, dots=0, tuplet=None))
        case _:
            assert_never(symbol)


# --- Drawing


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


def draw_glyph[S: cairo.Surface](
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


def draw_symbol[S: cairo.Surface](
    cr: cairo.Context[S], symbol: Symbol, x: float, y: float, size: float
) -> None:
    """Fill `symbol` with the current source, its reference point at (x, y).

    `size` is one staff space in the context's user units.
    """
    match symbol:
        case NoteSymbol():
            parts = _note_parts(symbol)
            hx, hy = parts.head_origin
            draw_glyph(cr, symbol.head, x + hx * size, y + hy * size, size)
            if parts.stem is not None:
                sx, y_bottom, y_top = parts.stem
                cr.save()
                cr.set_line_width(STEM_THICKNESS * size)
                cr.set_line_cap(cairo.LINE_CAP_BUTT)
                cr.move_to(x + sx * size, y + y_bottom * size)
                cr.line_to(x + sx * size, y + y_top * size)
                cr.stroke()
                cr.restore()
            if parts.flag_origin is not None and symbol.flag is not None:
                fx, fy = parts.flag_origin
                draw_glyph(cr, symbol.flag, x + fx * size, y + fy * size, size)
            dots = parts.dots
        case RestSymbol():
            draw_glyph(cr, symbol.glyph, x, y, size, Placement.CENTER, symbol.angle)
            right = bbox(replace(symbol, dots=0, tuplet=None)).right
            dots = _dot_centres(right, 0.0, symbol.dots)
        case _:
            assert_never(symbol)
    for dx, dy in dots:
        draw_glyph(
            cr,
            smufl.AUGMENTATION_DOT,
            x + dx * size,
            y + dy * size,
            size,
            Placement.CENTER,
        )
    for glyph, ox, oy in _tuplet_glyphs(symbol):
        draw_glyph(cr, glyph, x + ox * size, y + oy * size, size * TUPLET_SCALE)
