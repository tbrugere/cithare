from fractions import Fraction

from cithare.music.score import (
    Chord,
    ChordChange,
    ChordKind,
    Note,
    Pitch,
    PitchClass,
    Score,
)
from cithare.music.transpose import (
    Transposition,
    lowered_string,
    playability,
    simplify_chords,
    transpose,
    transpositions,
)

GROUPS = tuple(PitchClass.parse(n) for n in ("C", "G", "D", "A", "E", "F"))
MAJOR, MINOR = ChordKind.MAJOR, ChordKind.MINOR


def chord(name: str) -> Chord:
    if name.endswith("m7"):
        return Chord(PitchClass.parse(name[:-2]), ChordKind.MINOR_SEVENTH)
    if name.endswith("7"):
        return Chord(PitchClass.parse(name[:-1]), ChordKind.SEVENTH)
    if name.endswith("m"):
        return Chord(PitchClass.parse(name[:-1]), MINOR)
    return Chord(PitchClass.parse(name))


def score(chords: list[str], notes: list[int] | None = None) -> Score:
    melody = [Note(Fraction(1), Pitch(m)) for m in notes or [60, 62, 64, 65] * 2]
    changes = [ChordChange(Fraction(i), chord(c)) for i, c in enumerate(chords)]
    return Score("t", list(melody), changes)


def test_pitch_class_names_and_shift() -> None:
    assert PitchClass.parse("Bb").semitone == 10
    assert (PitchClass.parse("A") + 1).name == "Bb"
    assert (PitchClass.parse("B") + 1).name == "C"
    assert (chord("F#m") + 1).symbol == "Gm"


def test_simplify_merges_repeated_triads() -> None:
    s = simplify_chords(score(["G", "G7", "Am7", "C"]))
    assert [c.chord.symbol for c in s.chords] == ["G", "Am", "C"]
    assert [c.offset for c in s.chords] == [0, 2, 3]


def test_playability() -> None:
    names = ["C", "Am", "A", "Am", "Bb", "Dm", "E", "Em"]
    p = playability([chord(c) for c in names], GROUPS)
    assert [c.symbol for c in p.unplayable] == ["Bb"]
    # A is rarer than Am; E and Em tie, the major goes on the strings.
    assert [c.symbol for c in p.on_strings] == ["A", "E"]
    assert [c.symbol for c in p.minors] == ["Am", "Dm", "Em"]


def test_rarer_minor_goes_on_strings() -> None:
    p = playability([chord(c) for c in ["D", "Dm", "D", "G"]], GROUPS)
    assert [c.symbol for c in p.on_strings] == ["Dm"]
    assert p.minors == ()


def test_lowered_string() -> None:
    assert lowered_string(chord("Am")) == ("C#", "C")
    assert lowered_string(chord("Em")) == ("G#", "G")
    assert lowered_string(chord("Dm")) == ("F#", "F")


def best_transposition(s: Score, groups, fits) -> Transposition | None:
    ranked = transpositions(s, groups, fits)
    return ranked[0] if ranked else None


def strings(low: int, high: int):
    """Shifts keeping the default melody (60 to 65) within MIDI low..high."""
    return lambda shift: low <= 60 + shift and 65 + shift <= high


def test_best_transposition_finds_a_playable_key() -> None:
    # In Bb: Bb, Eb, F, Gm. A tone up (C, F, G, Am) is all playable.
    s = score(["Bb", "Eb", "F", "Gm"])
    best = best_transposition(s, GROUPS, strings(60, 80))
    assert best is not None
    assert best.playability.unplayable == ()
    assert best.semitones == 2
    shifted = transpose(s, best.semitones)
    assert [c.chord.symbol for c in shifted.chords] == ["C", "F", "G", "Am"]
    assert [n.pitch.midi for n in shifted.notes()][:2] == [62, 64]


def test_already_playable_key_is_kept() -> None:
    best = best_transposition(score(["C", "F", "G"]), GROUPS, strings(60, 80))
    assert best is not None
    assert best.semitones == 0


def test_lowest_octave_leaves_most_room() -> None:
    # G, C, D is playable as is, but a fifth down (C, F, G) is lower.
    best = best_transposition(score(["G", "C", "D"]), GROUPS, strings(53, 80))
    assert best is not None
    assert best.semitones == -7


def test_range_decides_the_octave() -> None:
    best = best_transposition(score(["C", "F", "G"]), GROUPS, strings(72, 90))
    assert best is not None
    assert best.semitones == 12


def test_nothing_fits() -> None:
    assert transpositions(score(["C"]), GROUPS, lambda s: False) == []


def test_ranking() -> None:
    ranked = transpositions(score(["C", "F", "G"]), GROUPS, strings(60, 80))
    assert len(ranked) == 12
    counts = [len(t.playability.unplayable) for t in ranked]
    assert counts == sorted(counts)


def test_unplayable_time_breaks_ties() -> None:
    # F# for 7 beats then G: F# unplayable 7 beats as is; a semitone up,
    # G then G#, unplayable 1 beat only: that wins, though higher.
    s = score(["F#", "G"])
    s.chords[1] = ChordChange(Fraction(7), chord("G"))
    ranked = transpositions(s, GROUPS, lambda shift: shift in (0, 1))
    assert [t.semitones for t in ranked] == [1, 0]
