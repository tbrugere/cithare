"""Score model: a melody as a sequence of events, plus chord changes.

Durations and offsets are exact fractions of a quarter note (music21's
"quarter length"): a dotted eighth is `Fraction(3, 4)`.
"""

import re
from dataclasses import dataclass, field
from enum import Enum
from fractions import Fraction
from typing import Self


class Step(Enum):
    """Note name, valued by its semitones above C."""

    C = 0
    D = 2
    E = 4
    F = 5
    G = 7
    A = 9
    B = 11


@dataclass(frozen=True)
class PitchClass:
    """A note name with its alteration, without octave: C#, Bb."""

    step: Step
    alter: int = 0
    """Semitones: 1 sharp, -1 flat."""

    @property
    def name(self) -> str:
        return self.step.name + (
            "#" * self.alter if self.alter > 0 else "b" * -self.alter
        )


@dataclass(frozen=True)
class Pitch:
    """A spelled pitch. C4 is middle C (MIDI 60)."""

    step: Step
    octave: int
    alter: int = 0

    @classmethod
    def parse(cls, text: str) -> Self:
        """Parse "C4", "F#3", "Bb5"."""
        m = re.fullmatch(r"([A-G])(#*|b*)(-?\d+)", text.strip())
        if m is None:
            raise ValueError(f"not a pitch: {text!r} (expected e.g. C4, F#3, Bb5)")
        step, accidentals, octave = m.groups()
        alter = len(accidentals) if "#" in accidentals else -len(accidentals)
        return cls(Step[step], int(octave), alter)

    @property
    def midi(self) -> int:
        return 12 * (self.octave + 1) + self.step.value + self.alter

    @property
    def pitch_class(self) -> PitchClass:
        return PitchClass(self.step, self.alter)

    @property
    def name(self) -> str:
        return f"{self.pitch_class.name}{self.octave}"


@dataclass(frozen=True)
class Event:
    """Something that takes time in the melody. Not used directly: see
    `Note` and `Rest`."""

    duration: Fraction

    def __post_init__(self) -> None:
        if type(self) is Event:
            raise TypeError("Event is abstract: use Note or Rest")
        if self.duration <= 0:
            raise ValueError(f"non-positive duration {self.duration}")


@dataclass(frozen=True)
class Note(Event):
    pitch: Pitch
    tied_to_next: bool = False
    """Held into the next event, which must be a note of the same pitch. On
    the sheet the tie is drawn as parentheses."""


@dataclass(frozen=True)
class Rest(Event):
    pass


type MelodyEvent = Note | Rest
"""Every concrete event, for exhaustive `match` with `assert_never`."""


class ChordKind(Enum):
    """Chord quality, valued by its suffix in the chord symbol."""

    MAJOR = ""
    MINOR = "m"
    SEVENTH = "7"
    MINOR_SEVENTH = "m7"


@dataclass(frozen=True)
class Chord:
    root: PitchClass
    kind: ChordKind = ChordKind.MAJOR

    @property
    def symbol(self) -> str:
        """English chord symbol, as printed: "Dm", "G7", "Bb"."""
        return self.root.name + self.kind.value


@dataclass(frozen=True)
class ChordChange:
    offset: Fraction
    """From the start of the melody, in quarter notes."""
    chord: Chord


@dataclass
class Score:
    title: str
    melody: list[MelodyEvent] = field(default_factory=list[MelodyEvent])
    chords: list[ChordChange] = field(default_factory=list[ChordChange])

    def offsets(self) -> list[Fraction]:
        """Start of each melody event, in quarter notes."""
        result: list[Fraction] = []
        t = Fraction(0)
        for event in self.melody:
            result.append(t)
            t += event.duration
        return result

    @property
    def duration(self) -> Fraction:
        return sum((e.duration for e in self.melody), Fraction(0))

    def notes(self) -> list[Note]:
        return [e for e in self.melody if isinstance(e, Note)]

    def validate(self) -> None:
        """Raise ValueError if ties or chord changes are inconsistent."""
        for event, following in zip(self.melody, [*self.melody[1:], None], strict=True):
            if isinstance(event, Note) and event.tied_to_next:
                match following:
                    case Note(pitch=p) if p.midi == event.pitch.midi:
                        pass
                    case _:
                        raise ValueError(f"{event.pitch.name} tied to {following!r}")
        offsets = [c.offset for c in self.chords]
        if offsets != sorted(offsets):
            raise ValueError("chord changes out of order")
        if any(not 0 <= o < self.duration for o in offsets):
            raise ValueError("chord change outside the melody")
