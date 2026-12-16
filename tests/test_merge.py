from fractions import Fraction

from cithare.music.merge import (
    drop_leading_rests,
    merge_rests,
    merge_ties,
    simplify_rhythm,
)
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


def test_short_rest_after_a_long_note_merges() -> None:
    # Dotted quarter + eighth rest: a half note; quarter + quarter rest too
    # long a rest (more than half the note); eighth + eighth rest: merges.
    melody: list[Event] = [
        Note(Fraction(3, 2), A),
        Rest(Fraction(1, 2)),
        Note(Fraction(1), A),
        Rest(Fraction(1)),
        Note(Fraction(1, 2), A),
        Rest(Fraction(1, 4)),
    ]
    merged = merge_rests(Score("r", melody))
    assert durations(merged) == [2, 1, 1, Fraction(3, 4)]
    assert [type(e) for e in merged.melody] == [Note, Note, Rest, Note]


def test_rest_after_a_bar_stays() -> None:
    melody: list[Event] = [Note(Fraction(3, 2), A), Rest(Fraction(1, 2))]
    barred = Score("b", melody, bars=[Fraction(0), Fraction(3, 2)])
    assert durations(merge_rests(barred)) == [Fraction(3, 2), Fraction(1, 2)]


def test_tied_notes_count_as_one_for_rests() -> None:
    # Eighth tied to a half note (5 eighths), then a quarter rest: not more
    # than half of 5/2, so held in. The whole chain merges: 7 eighths, a
    # double-dotted half.
    melody: list[Event] = [
        tied(Fraction(1, 2)),
        Note(Fraction(2), A),
        Rest(Fraction(1)),
    ]
    assert durations(merge_rests(Score("t", melody), max_dots=2)) == [Fraction(7, 2)]
    # With one dot at most, the rest goes into the half note: a dotted half.
    assert durations(merge_rests(Score("t", melody))) == [Fraction(1, 2), 3]
    # A whole note tied to a quarter, then a quarter rest: a dotted whole.
    melody = [tied(Fraction(4)), Note(Fraction(1), A), Rest(Fraction(1))]
    assert durations(merge_rests(Score("w", melody))) == [6]


def test_a_merged_rest_lets_a_tie_merge() -> None:
    # Eighth tied to a half note: 5 eighths, no single value, the tie
    # stays. With the eighth rest after it held in: 6 eighths, a dotted
    # half.
    melody: list[Event] = [
        tied(Fraction(1, 2)),
        Note(Fraction(2), A),
        Rest(Fraction(1, 2)),
    ]
    score = Score("t", melody)
    assert durations(simplify_rhythm(score)) == [3]
    assert durations(simplify_rhythm(score, ties=False)) == [3]
    assert durations(simplify_rhythm(score, rests=False)) == [
        Fraction(1, 2),
        2,
        Fraction(1, 2),
    ]


def test_no_chain_merge_across_a_chord() -> None:
    # The chain cannot merge (a chord on the half note): the quarter rest
    # goes into the half note alone, a dotted half.
    melody: list[Event] = [
        tied(Fraction(1, 2)),
        Note(Fraction(2), A),
        Rest(Fraction(1)),
    ]
    chord = ChordChange(Fraction(1, 2), Chord(PitchClass.parse("D")))
    merged = merge_rests(Score("c", melody, chords=[chord]))
    assert durations(merged) == [Fraction(1, 2), 3]


def test_leading_rests_go() -> None:
    # 3/4 with a 3-beat rest then a pickup quarter: the rests go, the
    # chord set at 0 moves to the pickup, the chord of the rests' end too
    # (the later one wins), bars before the note go.
    d, g = (Chord(PitchClass.parse(n)) for n in ("D", "G"))
    melody: list[Event] = [
        Rest(Fraction(2)),
        Rest(Fraction(1)),
        Note(Fraction(1), A),
        Note(Fraction(3), A),
    ]
    score = Score(
        "p",
        melody,
        chords=[ChordChange(Fraction(0), d), ChordChange(Fraction(1), g)],
        bars=[Fraction(0), Fraction(3), Fraction(4)],
    )
    dropped = drop_leading_rests(score)
    assert durations(dropped) == [1, 3]
    assert dropped.chords == [ChordChange(Fraction(0), g)]
    assert dropped.bars == [Fraction(0), Fraction(1)]
    dropped.validate()


def test_all_rests_stay() -> None:
    melody: list[Event] = [Rest(Fraction(1))]
    assert drop_leading_rests(Score("r", melody)).melody == melody


def test_across_bars_without_measures() -> None:
    # A half note tied over the bar to a half note: a whole note, once the
    # bar lines are not drawn.
    melody: list[Event] = [tied(Fraction(2)), Note(Fraction(2), A)]
    score = Score("b", melody, bars=[Fraction(0), Fraction(2)])
    assert durations(simplify_rhythm(score)) == [2, 2]
    assert durations(simplify_rhythm(score, bars=False)) == [4]


def test_tuplets_never_merge() -> None:
    third = Fraction(1, 3)
    triplet = (3, 2)
    melody: list[Event] = [
        Note(third, Pitch(60), tied_to_next=True, tuplet=triplet),
        Note(third * 2, Pitch(60), tuplet=triplet),  # tied: a quarter in all
        Note(Fraction(1), Pitch(62)),
        Rest(third, tuplet=triplet),
        Rest(third * 2, tuplet=triplet),
    ]
    score = Score("s", melody)
    assert simplify_rhythm(score).melody == melody
