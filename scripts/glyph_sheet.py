"""Draw every glyph on an A4 PDF, for a visual check: bounding box in blue,
origin as a red cross, rotated quarter rests and a few glyphs assembled
through their anchors.

    uv run python scripts/glyph_sheet.py OUT.pdf
"""

import argparse
from pathlib import Path

import cairo

from cithare import glyphs
from cithare.durations import NoteValue
from cithare.glyphs import Glyph, symbols
from cithare.glyphs.symbols import Placement, draw_glyph

MM = 72 / 25.4  # points per millimetre
SPACE = 4.0  # staff space, mm
COLUMNS = 4
CELL_W = 45.0
CELL_H = 40.0


def cross[S: cairo.Surface](cr: cairo.Context[S], x: float, y: float) -> None:
    cr.set_source_rgb(0.9, 0.1, 0.1)
    cr.set_line_width(0.15)
    cr.move_to(x - 1.5, y)
    cr.line_to(x + 1.5, y)
    cr.move_to(x, y - 1.5)
    cr.line_to(x, y + 1.5)
    cr.stroke()


def bbox[S: cairo.Surface](cr: cairo.Context[S], g: Glyph, x: float, y: float) -> None:
    b = g.bbox
    cr.set_source_rgb(0.3, 0.5, 0.9)
    cr.set_line_width(0.1)
    cr.rectangle(
        x + b.left * SPACE,
        y + b.top * SPACE,
        (b.right - b.left) * SPACE,
        (b.bottom - b.top) * SPACE,
    )
    cr.stroke()


def label[S: cairo.Surface](
    cr: cairo.Context[S], text: str, x: float, y: float
) -> None:
    cr.set_source_rgb(0.3, 0.3, 0.3)
    cr.select_font_face("Helvetica")
    cr.set_font_size(3.0)
    cr.move_to(x, y)
    cr.show_text(text)


def glyph_cell[S: cairo.Surface](cr: cairo.Context[S], i: int, g: Glyph) -> None:
    x0 = 10 + (i % COLUMNS) * CELL_W
    y0 = 10 + (i // COLUMNS) * CELL_H
    x, y = x0 + 15, y0 + 20
    bbox(cr, g, x, y)
    cr.set_source_rgb(0, 0, 0)
    draw_glyph(cr, g, x, y, SPACE)
    cross(cr, x, y)
    label(cr, g.name, x0, y0 + CELL_H - 4)


def stem[S: cairo.Surface](
    cr: cairo.Context[S], x: float, y0: float, y1: float
) -> None:
    cr.set_source_rgb(0, 0, 0)
    cr.set_line_width(0.12 * SPACE)
    cr.move_to(x, y0)
    cr.line_to(x, y1)
    cr.stroke()


def eighth_notes[S: cairo.Surface](cr: cairo.Context[S], x: float, y: float) -> None:
    """An up-stem 8th and a down-stem 16th, placed through the anchors."""
    head = glyphs.NOTEHEAD_BLACK
    length = 3.5 * SPACE
    half_stem = 0.06 * SPACE
    cr.set_source_rgb(0, 0, 0)
    draw_glyph(cr, head, x, y, SPACE)
    up = head.anchors["stemUpSE"]
    sx, sy = x + up.x * SPACE, y + up.y * SPACE
    stem(cr, sx - half_stem, sy, sy - length)
    draw_glyph(cr, glyphs.FLAG_8TH_UP, sx - 2 * half_stem, sy - length, SPACE)

    x2 = x + 15
    draw_glyph(cr, head, x2, y, SPACE)
    down = head.anchors["stemDownNW"]
    sx, sy = x2 + down.x * SPACE, y + down.y * SPACE
    stem(cr, sx + half_stem, sy, sy + length)
    draw_glyph(cr, glyphs.FLAG_16TH_DOWN, sx, sy + length, SPACE)


def rotated_rests[S: cairo.Surface](cr: cairo.Context[S], x: float, y: float) -> None:
    for angle, dx in ((0.0, 0.0), (90.0, 40.0), (-30.0, 80.0)):
        cx = x + dx
        cr.set_source_rgb(0, 0, 0)
        draw_glyph(cr, glyphs.REST_QUARTER, cx, y, SPACE, Placement.CENTER, angle)
        cross(cr, cx, y)
        label(cr, f"restQuarter {angle:g} deg", cx - 10, y + 12)


def symbol_row[S: cairo.Surface](cr: cairo.Context[S], x: float, y: float) -> None:
    """Composite symbols as events produce them, with their bounding box."""
    row: list[symbols.Symbol] = [
        *(symbols.note(v) for v in NoteValue),
        symbols.note(NoteValue.HALF, 1),
        symbols.note(NoteValue.EIGHTH, 2),
        *(symbols.rest(v) for v in NoteValue),
        symbols.HORIZONTAL_QUARTER_REST,
        symbols.rest(NoteValue.QUARTER, 1),
    ]
    for i, s in enumerate(row):
        cx = x + (i % 7) * 26
        cy = y + (i // 7) * 24
        b = symbols.bbox(s)
        cr.set_source_rgb(0.3, 0.5, 0.9)
        cr.set_line_width(0.1)
        cr.rectangle(
            cx + b.left * SPACE,
            cy + b.top * SPACE,
            (b.right - b.left) * SPACE,
            (b.bottom - b.top) * SPACE,
        )
        cr.stroke()
        cr.set_source_rgb(0, 0, 0)
        symbols.draw_symbol(cr, s, cx, cy, SPACE)
        cross(cr, cx, cy)


def get_argument_parser(
    parser: argparse.ArgumentParser | None = None,
) -> argparse.ArgumentParser:
    if parser is None:
        parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("output", type=Path, help="PDF file to write")
    return parser


def main(output: Path) -> None:
    surface = cairo.PDFSurface(str(output), 210 * MM, 297 * MM)
    cr = cairo.Context(surface)
    cr.scale(MM, MM)
    for i, g in enumerate(glyphs.ALL):
        glyph_cell(cr, i, g)
    rows = -(-len(glyphs.ALL) // COLUMNS)
    y = 10 + rows * CELL_H + 15
    rotated_rests(cr, 30, y)
    eighth_notes(cr, 150, y)
    symbol_row(cr, 20, y + 35)
    surface.finish()


if __name__ == "__main__":
    parser = get_argument_parser()
    arguments = parser.parse_args()
    main(arguments.output)
