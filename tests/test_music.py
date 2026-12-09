from fractions import Fraction

import pytest

from cithare.glyphs import symbols
from cithare.music.score import (
    EVENT_TYPES,
    Chord,
    ChordChange,
    ChordKind,
    Ending,
    Free,
    Note,
    OnString,
    Pitch,
    PitchClass,
    Repeat,
    RepeatBar,
    Rest,
    Score,
    Step,
)

D4 = Pitch(62)


def test_midi() -> None:
    assert Pitch.parse("C4").midi == 60
    assert Pitch.parse("B#3").midi == 60
    assert Pitch.parse("A4").midi == 69


def test_names() -> None:
    assert Pitch.parse("Gb4").name == "F#"
    assert Pitch.parse("Gb4").name_with_octave == "F#4"
    assert Pitch.parse("E4").is_natural
    assert not Pitch.parse("Eb4").is_natural
    assert Pitch.parse("C-1").midi == 0
    assert Chord(PitchClass(Step.B, -1), ChordKind.SEVENTH).symbol == "Bb7"
    assert Chord(PitchClass(Step.D), ChordKind.MINOR).symbol == "Dm"


def test_event_types_registered() -> None:
    assert [Note, Rest] == EVENT_TYPES


def test_events_are_hashable_values() -> None:
    assert len({Rest(Fraction(1)), Rest(Fraction(1))}) == 1


def test_glyph_options() -> None:
    assert Note(Fraction(1), D4).glyph_options() == [symbols.QUARTER_NOTE]
    assert Note(Fraction(3), D4).glyph_options() == [symbols.dotted(symbols.HALF_NOTE)]
    assert Rest(Fraction(1)).glyph_options() == [
        symbols.QUARTER_REST,
        symbols.HORIZONTAL_QUARTER_REST,
    ]
    assert Rest(Fraction(1, 2)).glyph_options() == [symbols.EIGHTH_REST]


def test_constraints() -> None:
    assert Note(Fraction(1), D4).constraint() == OnString(D4)
    assert Rest(Fraction(1)).constraint() == Free()


def test_duration_needing_a_tie_rejected() -> None:
    with pytest.raises(ValueError):
        Note(Fraction(5), D4)


def test_positive_duration() -> None:
    with pytest.raises(ValueError):
        Rest(Fraction(0))


def tied_d() -> Score:
    """A D held 5 beats across a chord change, 3 under Dm and 2 under E."""
    return Score(
        "tie",
        melody=[
            Note(Fraction(3), D4, tied_to_next=True),
            Note(Fraction(2), D4),
            Rest(Fraction(1)),
        ],
        chords=[
            ChordChange(Fraction(0), Chord(PitchClass(Step.D), ChordKind.MINOR)),
            ChordChange(Fraction(3), Chord(PitchClass(Step.E))),
        ],
    )


def test_offsets_and_duration() -> None:
    s = tied_d()
    assert s.offsets() == [0, 3, 5]
    assert s.duration == 6
    assert len(s.notes()) == 2
    s.validate()


def test_tie_to_other_pitch_rejected() -> None:
    s = Score(
        "bad", melody=[Note(Fraction(1), D4, tied_to_next=True), Rest(Fraction(1))]
    )
    with pytest.raises(ValueError):
        s.validate()


def test_chord_outside_melody_rejected() -> None:
    s = tied_d()
    s.chords.append(ChordChange(Fraction(6), Chord(PitchClass(Step.A))))
    with pytest.raises(ValueError):
        s.validate()


def test_repeats_and_endings_checked() -> None:
    s = tied_d()
    s.repeats = [
        RepeatBar(Fraction(6), Repeat.END),
        RepeatBar(Fraction(0), Repeat.START),
    ]
    with pytest.raises(ValueError, match="out of order"):
        s.validate()
    s.repeats.reverse()
    s.validate()  # an end repeat at the very end is fine
    s.endings = [Ending(Fraction(7), "1")]
    with pytest.raises(ValueError, match="outside"):
        s.validate()


def test_parse_pitch() -> None:
    assert Pitch.parse("C4") == Pitch(60)
    assert Pitch.parse("F#3") == Pitch(54)
    assert Pitch.parse("Bb5") == Pitch.parse("A#5") == Pitch(82)
    for bad in ("H4", "C", "C#b4", "c4"):
        with pytest.raises(ValueError):
            Pitch.parse(bad)
