"""Score model: a melody as a sequence of events, plus chord changes.

Durations and offsets are exact fractions of a quarter note (music21's
"quarter length"): a dotted eighth is `Fraction(3, 4)`.

Events say what they look like (`glyph_options`, opaque symbols from
`cithare.glyphs.symbols`) and where they may go (`constraint`); the layout decides
the rest.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from enum import Enum
from fractions import Fraction
from typing import Protocol, Self

from cithare.glyphs import symbols
from cithare.glyphs.symbols import Symbol
from cithare.music.durations import NoteValue, Tuplet, written_value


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

    @property
    def semitone(self) -> int:
        """Semitones above C, from 0 to 11."""
        return (self.step.value + self.alter) % 12

    @classmethod
    def parse(cls, text: str) -> Self:
        """Parse "C", "F#", "Bb"."""
        m = re.fullmatch(r"([A-G])(#*|b*)", text.strip())
        if m is None:
            raise ValueError(f"not a note name: {text!r} (expected e.g. C, F#, Bb)")
        step, accidentals = m.groups()
        alter = len(accidentals) if "#" in accidentals else -len(accidentals)
        return cls(Step[step], alter)

    @classmethod
    def from_semitone(cls, semitone: int) -> "PitchClass":
        """The usual chord-root spelling: C#, Eb, F#, Ab, Bb."""
        return _CHORD_ROOTS[semitone % 12]

    def __add__(self, semitones: int) -> "PitchClass":
        return PitchClass.from_semitone(self.semitone + semitones)


_CHORD_ROOTS = tuple(
    PitchClass.parse(name)
    for name in ("C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")
)


_SHARP_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


@dataclass(frozen=True, order=True)
class Pitch:
    """A sounding pitch, as a MIDI number: C4 (middle C) is 60.

    Spelling is not kept: on the zither only the string matters, and string
    names use sharps (A#, not Bb).
    """

    midi: int

    @classmethod
    def parse(cls, text: str) -> Self:
        """Parse "C4", "F#3", "Bb5"."""
        m = re.fullmatch(r"([A-G])(#*|b*)(-?\d+)", text.strip())
        if m is None:
            raise ValueError(f"not a pitch: {text!r} (expected e.g. C4, F#3, Bb5)")
        step, accidentals, octave = m.groups()
        alter = len(accidentals) if "#" in accidentals else -len(accidentals)
        return cls(12 * (int(octave) + 1) + Step[step].value + alter)

    @property
    def octave(self) -> int:
        return self.midi // 12 - 1

    @property
    def name(self) -> str:
        """Without octave, with sharps: "A#"."""
        return _SHARP_NAMES[self.midi % 12]

    @property
    def name_with_octave(self) -> str:
        return f"{self.name}{self.octave}"

    @property
    def is_natural(self) -> bool:
        """True for the white keys: C, D, E, F, G, A, B."""
        return "#" not in self.name

    def __add__(self, semitones: int) -> "Pitch":
        return Pitch(self.midi + semitones)


@dataclass(frozen=True)
class OnString:
    """The event goes on the string playing `pitch`."""

    pitch: Pitch


@dataclass(frozen=True)
class Free:
    """No horizontal constraint: the layout puts it where there is room."""


type Constraint = OnString | Free
"""Where an event may go across the strings. The layout turns it into a
position with the sheet's geometry."""


class Event(Protocol):
    """Something that takes time in the melody.

    Do not subclass it: decorate concrete event classes with `@isevent`,
    which makes ty check them against this protocol where they are defined.
    """

    @property
    def duration(self) -> Fraction:
        """In quarter notes; must be writable as a single note (see
        `cithare.music.durations.written_value`): longer notes are tied."""
        ...

    @property
    def tuplet(self) -> Tuplet | None:
        """The tuplet the event is in, if any: (3, 2) for a triplet."""
        ...

    def glyph_options(self) -> Sequence[Symbol]:
        """Symbols this event may be drawn with, preferred first. Never
        empty."""
        ...

    def constraint(self) -> Constraint:
        """Where the event may go across the strings."""
        ...


EVENT_TYPES: list[type[Event]] = []
"""Every class decorated with `@isevent`, in definition order."""


def isevent[T: type[Event]](klass: T) -> T:
    """Mark `klass` as an event type: ty checks that it satisfies `Event`,
    and it is recorded in `EVENT_TYPES`.

    Not inheriting from the protocol keeps it out of the MRO, so a
    dataclass field can implement its read-only `duration` property.
    """
    EVENT_TYPES.append(klass)
    return klass


_NOTE_SYMBOLS = {
    NoteValue.WHOLE: symbols.WHOLE_NOTE,
    NoteValue.HALF: symbols.HALF_NOTE,
    NoteValue.QUARTER: symbols.QUARTER_NOTE,
    NoteValue.EIGHTH: symbols.EIGHTH_NOTE,
    NoteValue.SIXTEENTH: symbols.SIXTEENTH_NOTE,
}
_REST_SYMBOLS = {
    NoteValue.WHOLE: symbols.WHOLE_REST,
    NoteValue.HALF: symbols.HALF_REST,
    NoteValue.QUARTER: symbols.QUARTER_REST,
    NoteValue.EIGHTH: symbols.EIGHTH_REST,
    NoteValue.SIXTEENTH: symbols.SIXTEENTH_REST,
}


def _check_duration(duration: Fraction, tuplet: Tuplet | None) -> None:
    if duration <= 0:
        raise ValueError(f"non-positive duration {duration}")
    written_value(duration, tuplet)  # raises if it needs a tie


@isevent
@dataclass(frozen=True)
class Note:
    duration: Fraction
    pitch: Pitch
    tied_to_next: bool = False
    """Held into the next event, which must be a note of the same pitch. On
    the sheet the tie is drawn as parentheses."""
    tuplet: Tuplet | None = None
    """In a triplet...: drawn with the tuplet's number."""

    def __post_init__(self) -> None:
        _check_duration(self.duration, self.tuplet)

    def glyph_options(self) -> Sequence[Symbol]:
        value, dots = written_value(self.duration, self.tuplet)
        return [_in_tuplet(symbols.dotted(_NOTE_SYMBOLS[value], dots), self.tuplet)]

    def constraint(self) -> Constraint:
        return OnString(self.pitch)


@isevent
@dataclass(frozen=True)
class Rest:
    duration: Fraction
    tuplet: Tuplet | None = None

    def __post_init__(self) -> None:
        _check_duration(self.duration, self.tuplet)

    def glyph_options(self) -> Sequence[Symbol]:
        match written_value(self.duration, self.tuplet):
            case (NoteValue.QUARTER, 0):
                # Upright, then lying where space is short (as in the examples).
                options = [symbols.QUARTER_REST, symbols.HORIZONTAL_QUARTER_REST]
            case (value, dots):
                options = [symbols.dotted(_REST_SYMBOLS[value], dots)]
        return [_in_tuplet(o, self.tuplet) for o in options]

    def constraint(self) -> Constraint:
        return Free()


def _in_tuplet[T: (symbols.NoteSymbol, symbols.RestSymbol)](
    symbol: T, tuplet: Tuplet | None
) -> T:
    return symbol if tuplet is None else symbols.with_tuplet(symbol, tuplet[0])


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

    @property
    def minor(self) -> bool:
        return self.kind in (ChordKind.MINOR, ChordKind.MINOR_SEVENTH)

    def triad(self) -> "Chord":
        """Without its seventh: G7 -> G, Am7 -> Am."""
        return Chord(self.root, ChordKind.MINOR if self.minor else ChordKind.MAJOR)

    def __add__(self, semitones: int) -> "Chord":
        return Chord(self.root + semitones, self.kind)


@dataclass(frozen=True)
class ChordChange:
    offset: Fraction
    """From the start of the melody, in quarter notes."""
    chord: Chord


class Repeat(Enum):
    START = "start"
    """‖: the repeated passage starts here."""
    END = "end"
    """:‖ go back to the last start (or to the beginning)."""


@dataclass(frozen=True)
class RepeatBar:
    """A repeat sign, as written: repeats are not expanded."""

    offset: Fraction
    """From the start of the melody, in quarter notes: a measure boundary."""
    repeat: Repeat


@dataclass(frozen=True)
class Ending:
    """Start of a first, second... ending (volta)."""

    offset: Fraction
    number: str
    """As printed: "1", "2", "1, 2"."""


class Sign(Enum):
    SEGNO = "segno"
    CODA = "coda"


@dataclass(frozen=True)
class Navigation:
    """A segno, a coda, or a written jump: "D.C. al Fine", "To Coda",
    "Fine"."""

    offset: Fraction
    text: str
    """As written; empty for a bare sign."""
    sign: Sign | None = None
    at_end: bool = False
    """True for a jump or "Fine": it applies after the event that ends at
    `offset`, not to the one that starts there."""


@dataclass
class Score:
    title: str
    melody: list[Event] = field(default_factory=list[Event])
    chords: list[ChordChange] = field(default_factory=list[ChordChange])
    bars: list[Fraction] = field(default_factory=list[Fraction])
    """Start of each measure, in quarter notes; empty if unknown."""
    repeats: list[RepeatBar] = field(default_factory=list[RepeatBar])
    """In order; a start and an end may share an offset (:‖:)."""
    endings: list[Ending] = field(default_factory=list[Ending])
    navigation: list[Navigation] = field(default_factory=list[Navigation])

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
                        raise ValueError(
                            f"{event.pitch.name_with_octave} tied to {following!r}"
                        )
        offsets = [c.offset for c in self.chords]
        if offsets != sorted(offsets):
            raise ValueError("chord changes out of order")
        if any(not 0 <= o < self.duration for o in offsets):
            raise ValueError("chord change outside the melody")
        if self.bars != sorted(set(self.bars)):
            raise ValueError("bars out of order")
        for what, marks in (
            ("repeat", self.repeats),
            ("ending", self.endings),
            ("navigation mark", self.navigation),
        ):
            offsets = [m.offset for m in marks]
            if offsets != sorted(offsets):
                raise ValueError(f"{what}s out of order")
            if any(not 0 <= o <= self.duration for o in offsets):
                raise ValueError(f"{what} outside the melody")
