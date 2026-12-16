"""From a score as read to a laid out sheet the instrument can play:
chords simplified, key chosen, layout, chord box.

The key comes from `cithare.music.transpose`, which ranks the keys by
their chords. A key whose melody does not fit on the page is worthless
(no output at all), while an unplayable chord only gets a warning: so the
keys are laid out in their rank order, and the first that fits wins.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass, replace

from cithare.config import Config
from cithare.layout.compact import LayoutError, Style, lay_out
from cithare.layout.instrument import Sheet
from cithare.layout.legend import legend_entries, place_legend
from cithare.layout.placed import Layout
from cithare.layout.units import to_mm
from cithare.music.halve import halve_durations
from cithare.music.merge import simplify_rhythm
from cithare.music.score import Chord, ChordKind, Pitch, Score
from cithare.music.transpose import (
    Transposition,
    lowered_string,
    playability,
    simplify_chords,
    transpose,
    transpositions,
)

log = logging.getLogger(__name__)

MAX_KEYS = 4
"""Keys laid out at most before giving up: a layout that overflows takes
seconds."""


@dataclass(frozen=True)
class Arranged:
    score: Score
    """Transposed, chords simplified unless asked not to."""
    sheet: Sheet
    layout: Layout
    transposition: Transposition
    candidates: tuple[Transposition, ...]
    """The keys considered, best first (one if --transpose): the chosen
    one is the first whose layout fits."""


def arrange(
    score: Score,
    conf: Config,
    *,
    leftmost: Pitch | None = None,
    semitones: int | None = None,
    keep_sevenths: bool = False,
    keep_ties: bool = False,
    keep_rests: bool = False,
    halve: bool = False,
    no_measures: bool = False,
    double_dots: bool = False,
) -> Arranged:
    """Halve the durations if `halve` (`cithare.music.halve`); with
    `no_measures`, draw no bar lines and merge across them. Merge tied
    (into double-dotted values too if `double_dots`)
    notes, and short rests into the note before (unless
    `keep_ties`, `keep_rests`; see `cithare.music.merge`), simplify
    sevenths (unless `keep_sevenths`), transpose by `semitones` or into
    the best key whose layout fits (None), lay out. The leftmost string is
    `leftmost`, or as low as the highest note allows (`_leftmost`). Logs
    what the player must do. Raises
    LayoutError if no key tried fits."""
    if halve:
        score = halve_durations(score)
    score = simplify_rhythm(
        score,
        ties=not keep_ties,
        rests=not keep_rests,
        bars=not no_measures,
        max_dots=2 if double_dots else 1,
    )
    style = Style(bar_lines=not no_measures)
    if not keep_sevenths:
        score = simplify_chords(score)
    groups = conf.instrument.chords
    if semitones is None:
        keys = transpositions(score, groups, _fits(score, conf, leftmost))
        if not keys:
            log.warning("no transposition fits the melody on the strings")
    else:
        keys = []
    if not keys:
        shift = semitones or 0
        chords = [c.chord + shift for c in score.chords]
        keys = [Transposition(shift, playability(chords, groups))]
    error: LayoutError | None = None
    for key in keys[:MAX_KEYS]:
        shifted = transpose(score, key.semitones) if key.semitones else score
        low = leftmost or _leftmost(shifted, conf)
        sheet = Sheet(conf.instrument, conf.page, leftmost=low)
        try:
            layout = lay_out(shifted, sheet, style)
        except LayoutError as e:
            if len(keys) > 1:
                log.info("transposed by %+d: %s", key.semitones, e)
            error = error or e
            continue
        _report(key)
        entries = legend_entries(
            [c.chord for c in shifted.chords], groups, key.playability
        )
        legend = place_legend(
            entries,
            layout,
            to_mm(style.header),
            to_mm(sheet.page.height) - to_mm(style.footer),
        )
        layout = replace(layout, legend=legend)
        return Arranged(shifted, sheet, layout, key, tuple(keys[:MAX_KEYS]))
    assert error is not None
    raise error


RIGHT_MARGIN = 1
"""Strings left free right of the highest note: the last one is at the
page's edge, with no room for a flag or a chord label."""


def _leftmost(score: Score, conf: Config) -> Pitch:
    """The sheet's leftmost string by default: the highest note on the
    rightmost string of the sheet (but `RIGHT_MARGIN`), so that the sheet
    sits as far left on the instrument as it can (not past its lowest
    string). The notes get
    no more room (each string keeps its length), but the top left of the
    page, under longer unused strings, is less cut: room for the title."""
    lowest = conf.instrument.lowest_note
    strings = Sheet(conf.instrument, conf.page, leftmost=lowest).string_count()
    high = max(n.pitch.midi for n in score.notes())
    return Pitch(max(lowest.midi, high - (strings - 1 - RIGHT_MARGIN)))


def _fits(score: Score, conf: Config, leftmost: Pitch | None) -> Callable[[int], bool]:
    """Whether the melody shifted by some semitones fits on the strings:
    not below the instrument (or `leftmost`), nor above it, within the page
    width."""
    notes = [n.pitch.midi for n in score.notes()]
    low, high = min(notes), max(notes)
    lowest = conf.instrument.lowest_note
    strings = Sheet(conf.instrument, conf.page, leftmost=lowest).string_count()
    floor = (leftmost or lowest).midi
    ceiling = conf.instrument.highest_note.midi

    def fits(shift: int) -> bool:
        first = leftmost.midi if leftmost is not None else low + shift
        return (
            low + shift >= floor
            and high + shift <= ceiling
            and high + shift < first + strings
        )

    return fits


def _report(t: Transposition) -> None:
    p = t.playability
    if t.semitones:
        log.info("transposed by %+d semitones", t.semitones)
    for minor in p.minors:
        before, after = lowered_string(minor)
        log.info("%s: lower the %s string to %s", minor.symbol, before, after)
    if p.on_strings:
        names = ", ".join(c.symbol for c in p.on_strings)
        groups = ", ".join(_other(c).symbol for c in p.on_strings)
        log.warning(
            "play %s on the melody strings: the groups play %s, more frequent",
            names,
            groups,
        )
    if p.unplayable:
        names = ", ".join(c.symbol for c in p.unplayable)
        log.warning("not on the instrument: %s", names)


def _other(chord: Chord) -> Chord:
    """The same root in the other form: A <-> Am."""
    return Chord(chord.root, ChordKind.MAJOR if chord.minor else ChordKind.MINOR)
