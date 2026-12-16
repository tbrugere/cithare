from fractions import Fraction
from pathlib import Path

import pytest
import yaml

import cithare
from cithare.arrange import arrange
from cithare.config import Config
from cithare.input.reader import read_score
from cithare.layout.compact import LayoutError
from cithare.music.score import (
    Chord,
    ChordChange,
    ChordKind,
    Event,
    Note,
    Pitch,
    PitchClass,
    Score,
)
from cithare.stats import failure, stats

TUNE = Path(__file__).parent / "data" / "tune.abc"


def test_tune() -> None:
    read = read_score(TUNE, 0, None)
    done = arrange(read, Config(), semitones=0)
    figures = stats(read, done, automatic_key=False)
    assert figures["events"]["read"] == 16
    assert figures["events"]["drawn"] == 15  # the rest held into G
    assert figures["events"]["tied_notes"] == 1  # across a bar line
    assert figures["key"]["chosen"] == "by --transpose"
    assert [c["layout"] for c in figures["key"]["candidates"]] == ["chosen"]
    chords = {c["chord"]: c for c in figures["chords"]}
    assert list(chords) == ["C", "F", "G", "Am"]  # G7 written as G
    assert chords["Am"]["play"] == "group, C# string lowered to C"
    assert chords["C"]["quarters"] == 9
    assert sum(c["quarters"] for c in chords.values()) == 21
    assert figures["rhythm"]["most_frequent"] == "quarter"
    assert figures["rhythm"]["shortest"] == "eighth"
    assert any("--no-measures" in h for h in figures["hints"])


def _score(*chords: Chord) -> Score:
    melody: list[Event] = [Note(Fraction(2), Pitch(62)) for _ in chords]
    changes = [ChordChange(Fraction(2 * i), c) for i, c in enumerate(chords)]
    return Score("s", melody, changes, bars=[Fraction(2 * i) for i in range(4)])


def test_chords_and_hints() -> None:
    a, am, bb = (
        Chord(PitchClass.parse("A")),
        Chord(PitchClass.parse("A"), ChordKind.MINOR),
        Chord(PitchClass.parse("Bb")),
    )
    read = _score(a, am, a, bb)
    done = arrange(read, Config(), semitones=0)
    figures = stats(read, done, automatic_key=False)
    play = {c["chord"]: c["play"] for c in figures["chords"]}
    assert play == {
        "A": "group",
        "Am": "on the melody strings (A has the group)",
        "Bb": "not on the instrument",
    }
    assert [c["share"] for c in figures["chords"]] == [0.5, 0.25, 0.25]
    assert [c["changes"] for c in figures["chords"]] == [2, 1, 1]
    assert figures["rhythm"]["values"] == {"half": 4}
    hints = " ".join(figures["hints"])
    assert "--halve-durations" in hints
    assert "Bb not on the instrument" in hints


def test_failure_suggests_measures() -> None:
    read = _score(*[Chord(PitchClass.parse("C"))] * 4)
    figures = failure(read, LayoutError("event 3 of 4 (D4) does not fit on the page"))
    assert figures["measures"] == 4
    assert "--measures -2 then --measures 3-" in figures["hints"][0]


def test_command_prints_yaml(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    cithare.main(
        TUNE,
        tmp_path / "out.pdf",
        None,
        None,
        0,
        None,
        0,
        False,
        False,
        False,
        False,
        False,
        False,
        print_stats=True,
    )
    figures = yaml.safe_load(capsys.readouterr().out)
    assert figures["title"] == "Petit air de test"
    assert (tmp_path / "out.pdf").exists()


def test_no_chords() -> None:
    read = _score(*[Chord(PitchClass.parse("C"))] * 4)
    read.chords = []
    done = arrange(read, Config())  # the key chosen with no chords
    assert stats(read, done, automatic_key=False)["chords"] == []
