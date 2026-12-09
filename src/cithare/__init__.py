"""Chord zither score generator.

Command line: `python -m cithare` (or `cithare`), see `get_argument_parser`.
"""

import sys
from argparse import ArgumentParser
from pathlib import Path

import cairo

from cithare import config
from cithare.layout.instrument import Sheet
from cithare.layout.render import draw_sheet
from cithare.layout.units import to_pt
from cithare.music.score import Pitch


def get_argument_parser(parser: ArgumentParser | None = None) -> ArgumentParser:
    if parser is None:
        parser = ArgumentParser(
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
    return parser


def main(output: Path, config_path: Path | None, leftmost: Pitch | None) -> None:
    """Draw an empty sheet to `output`. For now: strings and cut line."""
    try:
        conf = config.load(config_path)
        sheet = Sheet(conf.instrument, conf.page, leftmost=leftmost)
    except (OSError, ValueError) as e:  # ConfigError is a ValueError
        sys.exit(f"cithare: {e}")
    surface = cairo.PDFSurface(
        str(output), to_pt(sheet.page.width), to_pt(sheet.page.height)
    )
    draw_sheet(cairo.Context(surface), sheet)
    surface.finish()


def run() -> None:
    """Entry point of the `cithare` command (see pyproject.toml)."""
    parser = get_argument_parser()
    arguments = parser.parse_args()
    main(arguments.output, arguments.config, arguments.leftmost)
