from fractions import Fraction
from pathlib import Path

import pytest

from cithare.input.measures import MeasureRange
from cithare.input.reader import InputError, read_score
from cithare.music.score import (
    Chord,
    ChordKind,
    Note,
    Pitch,
    PitchClass,
    Repeat,
    Rest,
    Score,
    Sign,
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


def test_triplet(tmp_path: Path) -> None:
    f = tmp_path / "triplet.abc"
    f.write_text("X:1\nT:t\nM:2/4\nL:1/8\nK:C\n(3CDE F2 |]\n")
    s = read_score(f)
    triplet = s.melody[:3]
    assert all(isinstance(e, Note) and e.tuplet == (3, 2) for e in triplet)
    assert [e.duration for e in triplet] == [Fraction(1, 3)] * 3
    assert s.melody[3].tuplet is None


def test_too_short_rejected(tmp_path: Path) -> None:
    f = tmp_path / "short.abc"
    f.write_text("X:1\nT:t\nM:2/4\nL:1/32\nK:C\nCDEF G8 A4 |]\n")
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


VERSES = DATA / "verses.abc"


def test_measure_range_parse() -> None:
    assert MeasureRange.parse("3-5") == MeasureRange(3, 5)
    assert MeasureRange.parse("3-") == MeasureRange(3, None)
    assert MeasureRange.parse("-5") == MeasureRange(None, 5)
    assert MeasureRange.parse("4") == MeasureRange(4, 4)
    assert MeasureRange.parse("0-0") == MeasureRange(0, 0)
    for bad in ["5-3", "-", "", "a-b", "1-2-3", "-1-"]:
        with pytest.raises(ValueError):
            MeasureRange.parse(bad)
    assert 0 in MeasureRange(None, 2) and 9 in MeasureRange(3, None)
    assert 2 not in MeasureRange(3, 5)


def test_measures_slice_melody_chords_and_bars() -> None:
    s = read_score(VERSES, measures=MeasureRange(2, 3))
    assert s.title == "Couplets"
    q = Fraction(1)
    assert melody_summary(s) == [
        ("D5", 2 * q, False),
        ("C5", q, False),
        ("B4", 2 * q, False),
        ("D5", q, False),  # tied into measure 4, not selected: tie dropped
    ]
    # C was set in measure 1 and holds in measure 2.
    assert chord_summary(s) == [(0, "C"), (3, "G")]
    assert s.bars == [0, 3]


def test_measures_open_ranges() -> None:
    start = read_score(VERSES, measures=MeasureRange(None, 1))  # with the pickup
    assert [n.pitch.name_with_octave for n in start.notes()] == ["G4", "C5", "E5"]
    assert start.bars == [0, 1]
    assert chord_summary(start) == [(1, "C")]
    end = read_score(VERSES, measures=MeasureRange(7, None))
    assert end.duration == 5
    assert end.bars == [0, 3]
    assert chord_summary(end) == [(0, "G"), (3, "C")]


def test_measures_start_on_a_tied_note() -> None:
    s = read_score(VERSES, measures=MeasureRange(4, 4))
    assert melody_summary(s)[0] == ("D5", Fraction(2), False)
    assert chord_summary(s) == [(0, "G")]


def test_measures_inside_a_repeat_are_read_once() -> None:
    s = read_score(VERSES, measures=MeasureRange(5, 6))
    assert s.duration == 6
    assert chord_summary(s) == [(0, "C"), (3, "F")]


def test_measures_out_of_range() -> None:
    with pytest.raises(InputError, match=r"no measure 20-30.*0 to 8"):
        read_score(VERSES, measures=MeasureRange(20, 30))


def test_measures_with_rests_only(tmp_path: Path) -> None:
    f = tmp_path / "rests.abc"
    f.write_text("X:1\nT:r\nM:2/4\nL:1/4\nK:C\nC D | z2 | E F |]\n")
    with pytest.raises(InputError, match="no notes"):
        read_score(f, measures=MeasureRange(2, 2))


def test_abc_measures_count_from_1_without_pickup() -> None:
    # music21 numbers the first ABC measure 0 even when it is complete.
    s = read_score(DATA / "tune.abc", measures=MeasureRange(1, 1))
    assert [n.pitch.name_with_octave for n in s.notes()] == ["C4", "E4", "G4"]
    xml = read_score(DATA / "tune.musicxml", measures=MeasureRange(1, 1))
    assert xml.duration == 4


def test_repeats_and_endings() -> None:
    abc = read_score(DATA / "repeats.abc")
    start, end = Repeat.START, Repeat.END
    assert [(r.offset, r.repeat) for r in abc.repeats] == [
        (0, start),
        (8, end),
        (10, start),
        (18, end),
    ]
    assert [(e.offset, e.number) for e in abc.endings] == [(6, "1"), (8, "2")]
    xml = read_score(DATA / "navigation.musicxml")
    assert [(r.offset, r.repeat) for r in xml.repeats] == [(0, start), (4, end)]
    assert [(e.offset, e.number) for e in xml.endings] == [(2, "1"), (4, "2")]
    assert read_score(DATA / "tune.abc").repeats == []
    part = read_score(DATA / "repeats.abc", measures=MeasureRange(4, 6))
    assert [(r.offset, r.repeat) for r in part.repeats] == [(2, end), (4, start)]
    assert [(e.offset, e.number) for e in part.endings] == [(0, "1"), (2, "2")]


def test_navigation_from_musicxml() -> None:
    s = read_score(DATA / "navigation.musicxml")
    assert [(n.offset, n.text, n.sign, n.at_end) for n in s.navigation] == [
        (0, "", Sign.SEGNO, False),
        (3, "To Coda", Sign.CODA, True),
        (8, "D.S. al Coda", None, True),
        (8, "", Sign.CODA, False),
        (12, "D.C. al Fine", None, True),
        (12, "Fine", None, True),
    ]
    # music21 drops them from ABC.
    assert read_score(DATA / "repeats.abc").navigation == []


def test_title_from_movement_title(tmp_path: Path) -> None:
    """A MusicXML title given as <movement-title> alone."""
    text = (DATA / "tune.musicxml").read_text()
    text = text.replace("<work-title>Air MusicXML</work-title>", "")
    text = text.replace("<score-partwise", "<score-partwise", 1).replace(
        "<part-list>", "<movement-title>Mouvement</movement-title><part-list>", 1
    )
    path = tmp_path / "file-name.musicxml"
    path.write_text(text)
    assert read_score(path).title == "Mouvement"


def test_title_from_file_name(tmp_path: Path) -> None:
    text = (DATA / "tune.musicxml").read_text()
    path = tmp_path / "file-name.musicxml"
    path.write_text(text.replace("<work-title>Air MusicXML</work-title>", ""))
    assert read_score(path).title == "file-name"
