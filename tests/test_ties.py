from fractions import Fraction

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
from cithare.music.ties import merge_ties

A = Pitch(69)


def tied(duration: Fraction) -> Note:
    return Note(duration, A, tied_to_next=True)


def durations(score: Score) -> list[Fraction]:
    return [e.duration for e in score.melody]


def test_syncopation_merges() -> None:
    # Eighth tied to a quarter: a dotted quarter.
    melody: list[Event] = [
        tied(Fraction(1, 2)),
        Note(Fraction(1), A),
        Rest(Fraction(1)),
    ]
    merged = merge_ties(Score("s", melody))
    assert durations(merged) == [Fraction(3, 2), Fraction(1)]
    first = merged.melody[0]
    assert isinstance(first, Note) and not first.tied_to_next


def test_chain_merges_while_writable() -> None:
    # 1/2 + 1/2 + 1 = 2 (a half note), then + 1 = 3 (dotted half).
    melody: list[Event] = [
        tied(Fraction(1, 2)),
        tied(Fraction(1, 2)),
        tied(Fraction(1)),
        Note(Fraction(1), A),
    ]
    assert durations(merge_ties(Score("c", melody))) == [Fraction(3)]


def test_unwritable_sum_stays_tied() -> None:
    # Quarter tied to a whole note: 5 quarters, no single value.
    melody: list[Event] = [tied(Fraction(1)), Note(Fraction(4), A)]
    merged = merge_ties(Score("u", melody))
    assert durations(merged) == [Fraction(1), Fraction(4)]
    first = merged.melody[0]
    assert isinstance(first, Note) and first.tied_to_next


def test_nothing_merges_across_a_bar_or_a_chord() -> None:
    melody: list[Event] = [tied(Fraction(1)), Note(Fraction(1), A)]
    across_bar = Score("b", melody, bars=[Fraction(0), Fraction(1)])
    assert durations(merge_ties(across_bar)) == [1, 1]
    chord = ChordChange(Fraction(1), Chord(PitchClass.parse("D")))
    across_chord = Score("c", melody, chords=[chord])
    assert durations(merge_ties(across_chord)) == [1, 1]
