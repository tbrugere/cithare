from fractions import Fraction

import pytest

from cithare.music.halve import halve_durations
from cithare.music.score import (
    Chord,
    ChordChange,
    Event,
    Note,
    Pitch,
    PitchClass,
    Rest,
    Score,
)

A = Pitch(69)


def test_durations_offsets_and_paired_measures() -> None:
    # 4/4 in half notes, with a 2-beat pickup: four measures.
    melody: list[Event] = [
        Note(Fraction(2), A),
        Note(Fraction(4), A),
        Note(Fraction(2), A),
        Rest(Fraction(2)),
        Note(Fraction(4), A),
        Note(Fraction(4), A),
    ]
    chord = ChordChange(Fraction(6), Chord(PitchClass.parse("G")))
    score = Score(
        "h", melody, chords=[chord], bars=[Fraction(o) for o in (0, 2, 6, 10, 14)]
    )
    halved = halve_durations(score)
    assert [e.duration for e in halved.melody] == [1, 2, 1, 1, 2, 2]
    assert halved.chords == [ChordChange(Fraction(3), chord.chord)]
    # The pickup alone, then measures in pairs: 2 + 2 beats each.
    assert halved.bars == [0, 1, 5]
    halved.validate()


def test_without_pickup_every_other_bar() -> None:
    melody: list[Event] = [Note(Fraction(4), A) for _ in range(4)]
    score = Score("h", melody, bars=[Fraction(o) for o in (0, 4, 8, 12)])
    assert halve_durations(score).bars == [0, 4]


def test_too_short_to_halve() -> None:
    melody: list[Event] = [Note(Fraction(1, 4), A)]
    with pytest.raises(ValueError, match="event 1 would be too short"):
        halve_durations(Score("s", melody))
