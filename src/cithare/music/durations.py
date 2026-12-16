"""Written note values: how a duration is notated (base value and dots).

Durations are exact fractions of a quarter note, as in `cithare.music.score`.
"""

from enum import Enum
from fractions import Fraction

MAX_DOTS = 2


class NoteValue(Enum):
    """Undotted note value, valued by its duration in quarter notes."""

    WHOLE = Fraction(4)
    HALF = Fraction(2)
    QUARTER = Fraction(1)
    EIGHTH = Fraction(1, 2)
    SIXTEENTH = Fraction(1, 4)


type Tuplet = tuple[int, int]
"""(actual, normal): `actual` notes in the time of `normal`, (3, 2) for a
triplet. A note of a tuplet lasts its written value times normal/actual."""


def written_value(
    duration: Fraction, tuplet: Tuplet | None = None
) -> tuple[NoteValue, int]:
    """Base value and number of dots of a single (untied) note or rest,
    lasting `duration`, in `tuplet` if any (a triplet eighth lasts 1/3).

    Raises ValueError if `duration` needs a tie, like 5 quarter notes.
    """
    if tuplet is not None:
        actual, normal = tuplet
        duration = duration * actual / normal
    for dots in range(MAX_DOTS + 1):
        # n dots multiply the base by 2 - 1/2^n.
        base = duration / (2 - Fraction(1, 2**dots))
        try:
            return NoteValue(base), dots
        except ValueError:
            continue
    raise ValueError(f"duration {duration} cannot be written as one note")


def _writable_durations() -> list[Fraction]:
    """Every single-note duration, longest first."""
    return sorted(
        {
            v.value * (2 - Fraction(1, 2**d))
            for v in NoteValue
            for d in range(MAX_DOTS + 1)
        },
        reverse=True,
    )


def split_duration(duration: Fraction) -> list[Fraction]:
    """Split `duration` into single-note durations to tie, longest first:
    5 quarter notes give [4, 1].

    Raises ValueError if no exact split exists (tuplets, 32nd notes...).
    """
    if duration <= 0:
        raise ValueError(f"non-positive duration {duration}")
    parts: list[Fraction] = []
    rest = duration
    for d in _writable_durations():
        while rest >= d:
            parts.append(d)
            rest -= d
    if rest:
        raise ValueError(f"duration {duration} cannot be written with tied notes")
    return parts
