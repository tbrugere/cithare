from fractions import Fraction
from pathlib import Path

import pytest

from cithare.input.reader import InputError, read_score
from cithare.music.score import (
    Chord,
    ChordKind,
    Note,
    Pitch,
    PitchClass,
    Rest,
    Score,
    Step,
)

DATA = Path(__file__).parent / "data"


def melody_summary(score: Score) -> list[tuple[str, Fraction, bool]]:
    """(pitch name or "rest", duration, tied) for each event."""
    out: list[tuple[str, Fraction, bool]] = []
    for e in score.melody:
        match e:
            case Note():
                out.append((e.pitch.name_with_octave, e.duration, e.tied_to_next))
            case Rest():
                out.append(("rest", e.duration, False))
            case _:
                raise AssertionError(e)
    return out


def chord_summary(score: Score) -> list[tuple[Fraction, str]]:
    return [(c.offset, c.chord.symbol) for c in score.chords]


def test_abc() -> None:
    s = read_score(DATA / "tune.abc")
    assert s.title == "Petit air de test"
    q = Fraction(1)
    assert melody_summary(s)[:9] == [
        ("C4", q, False),
        ("E4", q, False),
        ("G4", q, False),
        ("A4", 2 * q, False),
        ("F4", q, False),
        ("G4", 3 * q, True),  # tied over the bar...
        ("G4", q, False),  # ...where the chord changes
        ("rest", q, False),
        ("E4", q, False),
    ]
    assert s.duration == 21
    assert chord_summary(s) == [
        (0, "C"),
        (3, "F"),
        (6, "G"),
        (9, "C"),
        (12, "Am"),
        (15, "G7"),
        (18, "C"),
    ]


def test_musicxml() -> None:
    s = read_score(DATA / "tune.musicxml")
    assert s.title == "Air MusicXML"
    h = Fraction(1, 2)
    assert melody_summary(s) == [
        ("F4", Fraction(1), False),
        ("A4", h, False),
        ("G4", h, False),
        ("A#4", Fraction(3, 2), False),  # spelled Bb, we keep sharps
        ("rest", h, False),
        ("G4", Fraction(4), True),  # 5 beats over the bar line
        ("G4", Fraction(1), False),
        ("F4", Fraction(3), False),
    ]
    assert chord_summary(s) == [(0, "F"), (2, "Bb"), (4, "C7"), (8, "Dm")]
    assert s.chords[1].chord == Chord(PitchClass(Step.B, -1), ChordKind.MAJOR)


def test_long_note_split_into_ties(tmp_path: Path) -> None:
    f = tmp_path / "long.abc"
    f.write_text("X:1\nT:long\nM:4/4\nL:1/4\nK:C\nC5 D3 |]\n")
    s = read_score(f)
    assert melody_summary(s) == [
        ("C4", Fraction(4), True),
        ("C4", Fraction(1), False),
        ("D4", Fraction(3), False),
    ]
    assert s.melody[0].duration + s.melody[1].duration == 5
    assert isinstance(s.melody[1], Note) and s.melody[1].pitch == Pitch(60)


def test_tuplets_rejected(tmp_path: Path) -> None:
    f = tmp_path / "triplet.abc"
    f.write_text("X:1\nT:t\nM:2/4\nL:1/8\nK:C\n(3CDE F2 |]\n")
    with pytest.raises(InputError, match="measure"):
        read_score(f)


def test_unreadable_file(tmp_path: Path) -> None:
    f = tmp_path / "x.musicxml"
    f.write_text("not xml")
    with pytest.raises(InputError):
        read_score(f)


def test_missing_part() -> None:
    with pytest.raises(InputError, match="no part 3"):
        read_score(DATA / "tune.abc", part=3)


def test_bars_are_read() -> None:
    abc = read_score(DATA / "tune.abc")
    assert abc.bars == [Fraction(3 * k) for k in range(7)]
    xml = read_score(DATA / "tune.musicxml")
    assert xml.bars == [Fraction(0), Fraction(4), Fraction(8)]


def test_voice_declared_in_header_and_body() -> None:
    # music21 makes an empty first part from the header's "V:1".
    s = read_score(DATA / "voice_in_header.abc")
    assert [n.pitch.name_with_octave for n in s.notes()] == [
        "G4",
        "A4",
        "B4",
        "A4",
        "F#4",
        "G4",
    ]
    assert chord_summary(s) == [(0, "G"), (3, "D"), (6, "G")]
