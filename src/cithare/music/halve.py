"""Halving every duration: a score written with the half note as its beat
read with the quarter note instead (`--halve-durations`).

Offsets halve too, and measures would become half as long: they are
paired, keeping every other bar line, from the first full measure (after
a pickup).
"""

from dataclasses import replace
from fractions import Fraction

from cithare.music.durations import written_value
from cithare.music.score import Event, Note, Rest, Score


def halve_durations(score: Score) -> Score:
    """Raises ValueError if a value gets too short to be written (shorter
    than the shortest note value)."""
    half = Fraction(1, 2)
    melody: list[Event] = []
    for i, event in enumerate(score.melody):
        try:
            written_value(event.duration * half, event.tuplet)
        except ValueError as e:
            raise ValueError(
                f"cannot halve the durations: event {i + 1} would be too short"
            ) from e
        assert isinstance(event, Note | Rest)
        melody.append(replace(event, duration=event.duration * half))
    return replace(
        score,
        melody=melody,
        chords=[replace(c, offset=c.offset * half) for c in score.chords],
        bars=_paired([b * half for b in score.bars]),
        repeats=[replace(r, offset=r.offset * half) for r in score.repeats],
        endings=[replace(e, offset=e.offset * half) for e in score.endings],
        navigation=[replace(n, offset=n.offset * half) for n in score.navigation],
    )


def _paired(bars: list[Fraction]) -> list[Fraction]:
    """Every other bar line, from the first full measure: a first measure
    shorter than the second is a pickup, kept alone."""
    if len(bars) >= 3 and bars[1] - bars[0] < bars[2] - bars[1]:
        return [bars[0], *bars[1::2]]
    return bars[::2]
