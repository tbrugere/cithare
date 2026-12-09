"""Chord zither score generator.

Command line: `python -m cithare` (or `cithare`), see `get_argument_parser`.
"""

import logging
import sys
from argparse import ArgumentParser
from pathlib import Path

from cithare import config
from cithare.input.measures import MeasureRange
from cithare.input.reader import InputError, read_score
from cithare.layout.compact import LayoutError, lay_out
from cithare.layout.instrument import Sheet
from cithare.layout.render import write_pdf
from cithare.music.score import Pitch


def get_argument_parser(parser: ArgumentParser | None = None) -> ArgumentParser:
    if parser is None:
        parser = ArgumentParser(
            prog="cithare", description="Chord zither score generator."
        )
    parser.add_argument(
        "score",
        type=Path,
        help="score to read: MusicXML, ABC, or any format music21 reads",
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
        help="pitch of the sheet's leftmost string, e.g. D4 "
        "(default: the lowest note of the score)",
    )
    parser.add_argument(
        "--part",
        type=int,
        default=0,
        metavar="N",
        help="part holding the melody, from 0, counting only parts with "
        "notes (default: 0)",
    )
    parser.add_argument(
        "--measures",
        type=MeasureRange.parse,
        default=None,
        metavar="A-B",
        help="engrave measures A to B only (also A-, -B, or A alone), numbered "
        "from 1 as in the file, a pickup being 0; repeats are not expanded "
        "(default: all)",
    )
    return parser


def main(
    score_path: Path,
    output: Path,
    config_path: Path | None,
    leftmost: Pitch | None,
    part: int,
    measures: MeasureRange | None,
) -> None:
    """Read `score_path`, lay it out and write the PDF to `output`."""
    logging.basicConfig(format="cithare: %(message)s", level=logging.INFO)
    try:
        conf = config.load(config_path)
        score = read_score(score_path, part, measures)
        if leftmost is None:
            leftmost = min(n.pitch for n in score.notes())
        sheet = Sheet(conf.instrument, conf.page, leftmost=leftmost)
        layout = lay_out(score, sheet)
    except (OSError, InputError, LayoutError, ValueError) as e:
        sys.exit(f"cithare: {e}")
    write_pdf(output, sheet, layout, score.title)
    logging.info(
        "%s: %d events, leftmost string %s, wrote %s",
        score.title,
        len(score.melody),
        leftmost.name_with_octave,
        output,
    )


def run() -> None:
    """Entry point of the `cithare` command (see pyproject.toml)."""
    parser = get_argument_parser()
    arguments = parser.parse_args()
    main(
        arguments.score,
        arguments.output,
        arguments.config,
        arguments.leftmost,
        arguments.part,
        arguments.measures,
    )
