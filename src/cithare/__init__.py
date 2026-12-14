"""Chord zither score generator.

Command line: `python -m cithare` (or `cithare`), see `get_argument_parser`.
"""

import logging
import sys
from argparse import ArgumentParser, Namespace
from pathlib import Path

import yaml

from cithare import config, configure, stats
from cithare.arrange import arrange
from cithare.input.measures import MeasureRange
from cithare.input.reader import InputError, read_score
from cithare.layout.compact import LayoutError
from cithare.layout.render import write_pdf
from cithare.music.score import Pitch
from cithare.system import default_output, open_file


def get_argument_parser(parser: ArgumentParser | None = None) -> ArgumentParser:
    if parser is None:
        parser = ArgumentParser(
            prog="cithare",
            description="Chord zither score generator.",
            epilog="Edit the configuration: cithare config --help.",
        )
    main_group = parser.add_argument_group("score")
    simplifications = parser.add_argument_group("simplifications")
    advanced = parser.add_argument_group("advanced")
    main_group.add_argument(
        "score",
        type=Path,
        help="score to read: MusicXML or ABC",
    )
    main_group.add_argument(
        "output",
        type=Path,
        nargs="?",
        default=default_output(),
        help=f"PDF file to write (default: {default_output()})",
    )
    advanced.add_argument(
        "--config",
        type=Path,
        default=None,
        metavar="FILE",
        help=f"instrument and page settings (default: {config.default_path()} "
        "if it exists, else built-in defaults)",
    )
    advanced.add_argument(
        "--leftmost",
        type=Pitch.parse,
        default=None,
        metavar="PITCH",
        help="pitch of the sheet's leftmost string, e.g. D4 "
        "(default: as low as the highest note, on the sheet's rightmost "
        "string, allows)",
    )
    advanced.add_argument(
        "--part",
        type=int,
        default=0,
        metavar="N",
        help="part holding the melody, from 0, counting only parts with "
        "notes (default: 0)",
    )
    main_group.add_argument(
        "--measures",
        type=MeasureRange.parse,
        default=None,
        metavar="A-B",
        help="engrave measures A to B only (also A-, -B, or A alone), numbered "
        "from 1 as in the file, a pickup being 0; repeats are not expanded "
        "(default: all)",
    )
    simplifications.add_argument(
        "--transpose",
        type=int,
        default=None,
        metavar="N",
        help="transpose by N semitones, 0 to keep the key (default: the key "
        "with the fewest unplayable chords, sounding the shortest time, then "
        "the lowest melody, nearest to the original)",
    )
    simplifications.add_argument(
        "--keep-sevenths",
        action="store_true",
        help="write seventh chords as such (default: as plain triads, G7 as G)",
    )
    simplifications.add_argument(
        "--keep-ties",
        action="store_true",
        help="keep tied notes as written (default: merged into one note when "
        "one value, maybe dotted, writes them and no bar line or chord falls "
        "between them)",
    )
    simplifications.add_argument(
        "--keep-rests",
        action="store_true",
        help="keep rests as written (default: a rest at most half the note "
        "before it is held into that note, on the same conditions as ties)",
    )
    simplifications.add_argument(
        "--no-simplify-rhythm",
        action="store_true",
        help="keep the rhythm as written: both --keep-ties and --keep-rests",
    )
    simplifications.add_argument(
        "--halve-durations",
        action="store_true",
        help="halve every duration, for a score written with the half note "
        "as its beat; measures are paired to keep their length",
    )
    simplifications.add_argument(
        "--no-measures",
        action="store_true",
        help="draw no bar lines (repeat signs stay), and merge ties and "
        "rests across them",
    )
    simplifications.add_argument(
        "--double-dots",
        action="store_true",
        help="let ties and rests merge into double-dotted values (default: "
        "one dot at most)",
    )
    main_group.add_argument(
        "--open",
        action="store_true",
        help="open the PDF once written",
    )
    advanced.add_argument(
        "--stats",
        action="store_true",
        help="print what the run gives, as YAML: key, chords and what they "
        "ask, note values, the chord box, and hints of options to try",
    )
    return parser


def main(
    score_path: Path,
    output: Path,
    config_path: Path | None,
    leftmost: Pitch | None,
    part: int,
    measures: MeasureRange | None,
    transpose: int | None,
    keep_sevenths: bool,
    keep_ties: bool,
    keep_rests: bool,
    halve_durations: bool,
    no_measures: bool,
    double_dots: bool,
    open_pdf: bool = False,
    print_stats: bool = False,
) -> None:
    """Read `score_path`, lay it out and write the PDF to `output`."""
    logging.basicConfig(format="cithare: %(message)s", level=logging.INFO)
    try:
        conf = config.load(config_path)
        score = read_score(score_path, part, measures)
    except (OSError, InputError, ValueError) as e:
        sys.exit(f"cithare: {e}")
    try:
        done = arrange(
            score,
            conf,
            leftmost=leftmost,
            semitones=transpose,
            keep_sevenths=keep_sevenths,
            keep_ties=keep_ties,
            keep_rests=keep_rests,
            halve=halve_durations,
            no_measures=no_measures,
            double_dots=double_dots,
        )
    except (LayoutError, ValueError) as e:
        if print_stats:
            _print_yaml(stats.failure(score, e))
        sys.exit(f"cithare: {e}")
    write_pdf(output, done.sheet, done.layout, done.score.title)
    logging.info(
        "%s: %d events, leftmost string %s, wrote %s",
        done.score.title,
        len(done.score.melody),
        done.sheet.leftmost.name_with_octave if done.sheet.leftmost else "?",
        output,
    )
    if print_stats:
        _print_yaml(stats.stats(score, done, automatic_key=transpose is None))
    if open_pdf:
        open_file(output)


def _print_yaml(figures: dict[str, object]) -> None:
    sys.stdout.write(yaml.safe_dump(figures, sort_keys=False, allow_unicode=True))
    sys.stdout.flush()  # before the error message, on stderr


def run() -> None:
    """Entry point of the `cithare` command (see pyproject.toml); `cithare
    config ...` edits the configuration (`cithare.configure`)."""
    if sys.argv[1:2] == ["config"]:
        configure.run(sys.argv[2:])
        return
    call_main(get_argument_parser().parse_args())


def call_main(arguments: Namespace) -> None:
    """`main` with parsed arguments."""
    main(
        arguments.score,
        arguments.output,
        arguments.config,
        arguments.leftmost,
        arguments.part,
        arguments.measures,
        arguments.transpose,
        arguments.keep_sevenths,
        arguments.keep_ties or arguments.no_simplify_rhythm,
        arguments.keep_rests or arguments.no_simplify_rhythm,
        arguments.halve_durations,
        arguments.no_measures,
        arguments.double_dots,
        arguments.open,
        arguments.stats,
    )
