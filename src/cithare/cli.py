"""Command line entry point.

For now it draws an empty sheet (strings, thick first string, cut line): a
smoke test of the Cairo toolchain until the real renderer exists.
"""

import argparse
from pathlib import Path

import cairo

from cithare.instrument import Instrument
from cithare.units import to_pt


def draw_sheet[S: cairo.Surface](cr: cairo.Context[S], instrument: Instrument) -> None:
    height = to_pt(instrument.page_height)
    cr.set_source_rgb(0.8, 0.8, 0.8)
    cr.set_line_width(0.5)
    for i in range(instrument.string_count()):
        x = to_pt(instrument.string_x(i))
        cr.move_to(x, 0)
        cr.line_to(x, height)
        cr.stroke()

    cr.set_source_rgb(0.2, 0.2, 0.2)
    cr.set_line_width(2.0)
    x = to_pt(instrument.string_x(0))
    cr.move_to(x, 0)
    cr.line_to(x, height)
    cr.stroke()

    top, bottom = instrument.cut_line(shift=0)
    cr.set_dash([6.0, 3.0])
    cr.set_line_width(0.8)
    cr.move_to(to_pt(top.x), to_pt(top.y))
    cr.line_to(to_pt(bottom.x), to_pt(bottom.y))
    cr.stroke()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="cithare", description="Chord zither score generator."
    )
    parser.add_argument("output", type=Path, help="PDF file to write")
    args = parser.parse_args(argv)

    instrument = Instrument()
    surface = cairo.PDFSurface(
        str(args.output), to_pt(instrument.page_width), to_pt(instrument.page_height)
    )
    draw_sheet(cairo.Context(surface), instrument)
    surface.finish()
