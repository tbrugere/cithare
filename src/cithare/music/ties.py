"""Merging tied notes into single notes, where the sheet loses nothing.

Scores often tie notes inside a measure to show the beats, as in a
syncopation written as an eighth tied to a quarter. On the zither the
beats are not read, and one glyph takes less room than two: a note tied
to the next becomes one note when their total duration is written with a
single (maybe dotted) value and nothing falls between them (a bar line,
a chord change, a repeat sign, an ending, a jump).
"""

from dataclasses import replace
from fractions import Fraction

from cithare.music.durations import written_value
from cithare.music.score import Event, Note, Score


def merge_ties(score: Score) -> Score:
    marks = {
        *score.bars,
        *(c.offset for c in score.chords),
        *(r.offset for r in score.repeats),
        *(e.offset for e in score.endings),
        *(n.offset for n in score.navigation),
    }
    melody: list[Event] = []
    time = Fraction(0)
    for event in score.melody:
        last = melody[-1] if melody else None
        if (
            isinstance(last, Note)
            and last.tied_to_next
            and isinstance(event, Note)
            and time not in marks
            and _writable(last.duration + event.duration)
        ):
            melody[-1] = replace(
                last,
                duration=last.duration + event.duration,
                tied_to_next=event.tied_to_next,
            )
        else:
            melody.append(event)
        time += event.duration
    return replace(score, melody=melody)


def _writable(duration: Fraction) -> bool:
    try:
        written_value(duration)
    except ValueError:
        return False
    return True
