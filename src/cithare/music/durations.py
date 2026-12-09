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


def written_value(duration: Fraction) -> tuple[NoteValue, int]:
    """Base value and number of dots of a single (untied) note or rest.

    Raises ValueError if `duration` needs a tie, like 5 quarter notes.
    """
    for dots in range(MAX_DOTS + 1):
        # n dots multiply the base by 2 - 1/2^n.
        base = duration / (2 - Fraction(1, 2**dots))
        try:
            return NoteValue(base), dots
        except ValueError:
            continue
    raise ValueError(f"duration {duration} cannot be written as one note")
