"""Command line entry point.

For now it draws an empty sheet (strings, thick leftmost string, cut line):
a smoke test of the geometry and of Cairo until the real renderer exists.
"""

import argparse
from pathlib import Path

import cairo

from cithare import config
from cithare.instrument import Sheet
from cithare.model import Pitch
from cithare.units import to_pt


def draw_sheet[S: cairo.Surface](cr: cairo.Context[S], sheet: Sheet) -> None:
    height = to_pt(sheet.page.height)
    cr.set_source_rgb(0.8, 0.8, 0.8)
    cr.set_line_width(0.5)
    for i in range(sheet.string_count()):
        x = to_pt(sheet.string_x(i))
        cr.move_to(x, 0)
        cr.line_to(x, height)
        cr.stroke()

    cr.set_source_rgb(0.2, 0.2, 0.2)
    cr.set_line_width(2.0)
    x = to_pt(sheet.string_x(0))
    cr.move_to(x, 0)
    cr.line_to(x, height)
    cr.stroke()

    cut = sheet.cut_line()
    if cut is None:
        return
    top, bottom = cut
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
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        metavar="FILE",
        help=f"instrument and page settings (default: {config.default_path()} "
        "if it exists, else built-in defaults)",
    )
    parser.add_argument(
        "--leftmost",
        type=Pitch.parse,
        default=None,
        metavar="PITCH",
        help="pitch of the score's leftmost string, e.g. D4 "
        "(default: the instrument's lowest note)",
    )
    args = parser.parse_args(argv)

    try:
        conf = config.load(args.config)
        sheet = Sheet(conf.instrument, conf.page, leftmost=args.leftmost)
    except (OSError, ValueError) as e:  # ConfigError is a ValueError
        parser.exit(2, f"cithare: {e}\n")
    surface = cairo.PDFSurface(
        str(args.output), to_pt(sheet.page.width), to_pt(sheet.page.height)
    )
    draw_sheet(cairo.Context(surface), sheet)
    surface.finish()
