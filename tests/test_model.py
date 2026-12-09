from fractions import Fraction

import pytest

from cithare import symbols
from cithare.durations import NoteValue
from cithare.model import (
    Chord,
    ChordChange,
    ChordKind,
    Event,
    Free,
    Note,
    OnString,
    Pitch,
    PitchClass,
    Rest,
    Score,
    Step,
)

D4 = Pitch(Step.D, 4)


def test_midi() -> None:
    assert Pitch(Step.C, 4).midi == 60
    assert Pitch(Step.B, 3, alter=1).midi == 60
    assert Pitch(Step.A, 4).midi == 69


def test_names() -> None:
    assert Pitch(Step.F, 4, alter=1).name == "F#4"
    assert Chord(PitchClass(Step.B, -1), ChordKind.SEVENTH).symbol == "Bb7"
    assert Chord(PitchClass(Step.D), ChordKind.MINOR).symbol == "Dm"


def test_every_event_implements_the_protocol() -> None:
    """ty catches a missing method statically; at run time a missing
    protocol method silently returns None, so check here too."""
    subclasses = Event.__subclasses__()
    assert {Note, Rest} <= set(subclasses)
    for cls in subclasses:
        for name in ("glyph_options", "constraint"):
            assert getattr(cls, name) is not getattr(Event, name), (cls, name)


def test_glyph_options() -> None:
    assert Note(Fraction(1), D4).glyph_options() == [symbols.QUARTER_NOTE]
    assert Note(Fraction(3), D4).glyph_options() == [
        symbols.note(NoteValue.HALF, dots=1)
    ]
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


def test_parse_pitch() -> None:
    assert Pitch.parse("C4") == Pitch(Step.C, 4)
    assert Pitch.parse("F#3") == Pitch(Step.F, 3, alter=1)
    assert Pitch.parse("Bb5") == Pitch(Step.B, 5, alter=-1)
    for bad in ("H4", "C", "C#b4", "c4"):
        with pytest.raises(ValueError):
            Pitch.parse(bad)
