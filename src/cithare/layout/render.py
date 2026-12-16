"""Drawing a laid-out sheet with Cairo.

The context is scaled once so that user units are millimetres; everything
below draws in page millimetres, y down.
"""

from __future__ import annotations

import itertools
import math
from pathlib import Path

import cairo

from cithare.glyphs import smufl
from cithare.glyphs.symbols import Placement, draw_glyph, draw_symbol
from cithare.layout.instrument import Sheet
from cithare.layout.legend import ARROW_HEAD, CHORD_FONT, legend_texts
from cithare.layout.marks import (
    BAR_LENGTH,
    MARK_FONT,
    REPEAT_GAP,
    SIGN_GLYPHS,
    SIGN_SCALE,
    annotation_parts,
    repeat_scale,
    repeat_width,
)
from cithare.layout.placed import BarLine, Layout, Legend
from cithare.layout.text import Font
from cithare.layout.units import to_mm, to_pt
from cithare.music.score import Note

MM_TO_PT = 72 / 25.4

STRING_GREY = (0.8, 0.8, 0.8)
CHORD_RED = (0.85, 0.15, 0.1)
MARK_RED = CHORD_RED
"""Bar lines, repeats and navigation, as in the examples."""
BAR_WIDTH = 0.3
TITLE_FONT = Font(bold=True, size=7.0)
STRING_NAME_FONT = Font(size=2.8)


def write_pdf(path: Path, sheet: Sheet, layout: Layout | None, title: str) -> None:
    surface = cairo.PDFSurface(
        str(path), to_pt(sheet.page.width), to_pt(sheet.page.height)
    )
    cr = cairo.Context(surface)
    cr.scale(MM_TO_PT, MM_TO_PT)
    draw_sheet(cr, sheet)
    _draw_title(cr, sheet, title)
    if layout is not None:
        draw_layout(cr, layout)
    surface.finish()


def draw_sheet[S: cairo.Surface](cr: cairo.Context[S], sheet: Sheet) -> None:
    """Strings, the thick first natural string, string names, cut line."""
    height = to_mm(sheet.page.height)
    count = sheet.string_count()
    leftmost = sheet.leftmost or sheet.instrument.lowest_note
    cr.save()
    cr.set_source_rgb(*STRING_GREY)
    cr.set_line_width(0.2)
    for i in range(count):
        x = to_mm(sheet.string_x(i))
        cr.move_to(x, 0)
        cr.line_to(x, height)
        cr.stroke()

    natural = next(i for i in range(count) if (leftmost + i).is_natural)
    cr.set_source_rgb(0.2, 0.2, 0.2)
    cr.set_line_width(0.7)
    x = to_mm(sheet.string_x(natural))
    cr.move_to(x, 0)
    cr.line_to(x, height)
    cr.stroke()

    cr.set_source_rgb(0.3, 0.3, 0.3)
    STRING_NAME_FONT.apply(cr)
    for i in range(count):
        name = (leftmost + i).name
        extents = cr.text_extents(name)
        cr.move_to(to_mm(sheet.string_x(i)) - extents.x_advance / 2, height - 3)
        cr.show_text(name)

    cut = sheet.cut_line()
    if cut is not None:
        cr.set_source_rgb(0.2, 0.2, 0.2)
        cr.set_dash([2.0, 1.0])
        cr.set_line_width(0.3)
        cr.move_to(to_mm(cut[0].x), to_mm(cut[0].y))
        for point in cut[1:]:
            cr.line_to(to_mm(point.x), to_mm(point.y))
        cr.stroke()
    cr.restore()


def _draw_title[S: cairo.Surface](
    cr: cairo.Context[S], sheet: Sheet, title: str
) -> None:
    cr.save()
    cr.set_source_rgb(0.1, 0.1, 0.4)
    TITLE_FONT.apply(cr)
    cr.move_to(to_mm(sheet.string_x(1)), 14)
    cr.show_text(title)
    cr.restore()


def draw_layout[S: cairo.Surface](cr: cairo.Context[S], layout: Layout) -> None:
    """Lines joining the events, symbols, tie brackets, chord labels, bar
    lines and repeat signs, ending numbers, navigation."""
    space = to_mm(layout.staff_space)
    points = [(to_mm(p.x), to_mm(p.y)) for p in layout.placed]
    cr.save()
    cr.set_source_rgb(0, 0, 0)
    cr.set_line_width(0.2)
    for (x0, y0), (x1, y1) in itertools.pairwise(points):
        cr.move_to(x0, y0)
        cr.line_to(x1, y1)
    cr.stroke()

    for p, (x, y) in zip(layout.placed, points, strict=True):
        draw_symbol(cr, p.symbol, x, y, space)

    # Ties: a bracket "(" left of the two tied heads, as in the examples.
    cr.set_line_width(0.25)
    for (p, (x0, y0)), (_, (x1, y1)) in itertools.pairwise(
        zip(layout.placed, points, strict=True)
    ):
        if isinstance(p.event, Note) and p.event.tied_to_next:
            left = min(x0, x1) - 1.3 * space
            top, bottom = min(y0, y1) - 0.6 * space, max(y0, y1) + 0.6 * space
            cr.move_to(left + 0.5 * space, top)
            cr.curve_to(
                left,
                top + 0.3 * (bottom - top),
                left,
                top + 0.7 * (bottom - top),
                left + 0.5 * space,
                bottom,
            )
            cr.stroke()

    cr.set_source_rgb(*CHORD_RED)
    layout.chord_font.apply(cr)
    for label in layout.labels:
        cr.move_to(to_mm(label.x), to_mm(label.y))
        cr.show_text(label.text)

    if layout.legend is not None:
        _draw_legend(cr, layout.legend)

    cr.set_source_rgb(*MARK_RED)
    for bar in layout.bars:
        _draw_bar_line(cr, bar, space)
    MARK_FONT.apply(cr)
    for note in layout.annotations:
        x, y = to_mm(note.x), to_mm(note.y)
        cr.move_to(x, y)
        cr.show_text(note.text)
        _, centre = annotation_parts(note.text, note.sign, space)
        if note.sign is not None and centre is not None:
            draw_glyph(
                cr,
                SIGN_GLYPHS[note.sign],
                x + centre[0],
                y + centre[1],
                SIGN_SCALE * space,
                Placement.CENTER,
            )
    cr.restore()


def _draw_legend[S: cairo.Surface](cr: cairo.Context[S], legend: Legend) -> None:
    """A white box with a thin frame; chords in red, notes in black."""
    box, texts, arrows = legend_texts(legend.entries, legend.full)
    x, y = to_mm(legend.x), to_mm(legend.y)
    cr.save()
    cr.rectangle(x, y, box.right - box.left, box.bottom - box.top)
    cr.set_source_rgb(1, 1, 1)
    cr.fill_preserve()
    cr.set_source_rgb(0, 0, 0)
    cr.set_line_width(0.2)
    cr.stroke()
    for text, font, tx, ty in texts:
        cr.set_source_rgb(*(CHORD_RED if font is CHORD_FONT else (0, 0, 0)))
        font.apply(cr)
        cr.move_to(x + tx, y + ty)
        cr.show_text(text)
    cr.set_source_rgb(0, 0, 0)
    cr.set_line_width(0.25)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    for x0, x1, ay in arrows:
        cr.move_to(x + x0, y + ay)
        cr.line_to(x + x1, y + ay)
        cr.move_to(x + x1 - ARROW_HEAD, y + ay - ARROW_HEAD * 0.6)
        cr.line_to(x + x1, y + ay)
        cr.line_to(x + x1 - ARROW_HEAD, y + ay + ARROW_HEAD * 0.6)
    cr.stroke()
    cr.restore()


def _across(bar: BarLine, half: float) -> tuple[float, float, float, float]:
    """Ends of a segment of half-length `half` across the melody line."""
    a = math.radians(bar.angle)
    nx, ny = -math.sin(a) * half, math.cos(a) * half
    x, y = to_mm(bar.x), to_mm(bar.y)
    return x - nx, y - ny, x + nx, y + ny


def _draw_bar_line[S: cairo.Surface](
    cr: cairo.Context[S], bar: BarLine, space: float
) -> None:
    if bar.repeat_start or bar.repeat_end:
        _draw_repeat(cr, bar, space)
        return
    x0, y0, x1, y1 = _across(bar, BAR_LENGTH * space / 2)
    cr.set_line_width(BAR_WIDTH)
    cr.move_to(x0, y0)
    cr.line_to(x1, y1)
    cr.stroke()


def _draw_repeat[S: cairo.Surface](
    cr: cairo.Context[S], bar: BarLine, space: float
) -> None:
    """SMuFL repeat signs, turned so that their dots point along the melody
    line: ‖: towards what follows, :‖ towards what precedes."""
    a = math.radians(bar.angle)
    x, y = to_mm(bar.x), to_mm(bar.y)
    if bar.repeat_start and bar.repeat_end:
        shift = (repeat_width(space) + REPEAT_GAP * space) / 2
        signs = [(smufl.REPEAT_RIGHT, -shift), (smufl.REPEAT_LEFT, shift)]
    elif bar.repeat_start:
        signs = [(smufl.REPEAT_LEFT, 0.0)]
    else:
        signs = [(smufl.REPEAT_RIGHT, 0.0)]
    for glyph, along in signs:
        draw_glyph(
            cr,
            glyph,
            x + along * math.cos(a),
            y + along * math.sin(a),
            repeat_scale(space),
            Placement.CENTER,
            bar.angle,
        )
