"""Merging events into one where the zither player loses nothing: a
string is plucked once, and one glyph takes less room than two.

- Tied notes: scores often tie notes inside a measure to show the beats,
  as in a syncopation written as an eighth tied to a quarter; the zither
  player does not read beats.
- A short rest after a longer note: the string rings on anyway.

Two events merge only when a single value, with at most one dot unless
asked, writes their total, and nothing falls between them: a bar line, a chord change, a
repeat sign, an ending, a jump. Notes and rests of tuplets never merge.
"""

from dataclasses import replace
from fractions import Fraction

from cithare.music.durations import written_value
from cithare.music.score import Event, Note, Rest, Score


def simplify_rhythm(
    score: Score,
    *,
    ties: bool = True,
    rests: bool = True,
    bars: bool = True,
    max_dots: int = 1,
) -> Score:
    """Merge tied notes (`ties`) and short rests (`rests`), not across bar
    lines if `bars` (they are drawn). A rest held into a note can let the
    notes tied to it merge too (an eighth tied to a half note, then an
    eighth rest: a dotted half), so ties are merged again after the
    rests. A merged value has at most `max_dots` dots."""
    if ties:
        score = merge_ties(score, bars=bars, max_dots=max_dots)
    if rests:
        score = merge_rests(drop_leading_rests(score), bars=bars, max_dots=max_dots)
        if ties:
            score = merge_ties(score, bars=bars, max_dots=max_dots)
    return score


def merge_ties(score: Score, *, bars: bool = True, max_dots: int = 1) -> Score:
    """A note tied to the next one becomes one note with it (not across a
    bar line if `bars`)."""
    marks = _marks(score, bars=bars)
    melody: list[Event] = []
    time = Fraction(0)
    for event in score.melody:
        last = melody[-1] if melody else None
        if (
            isinstance(last, Note)
            and last.tied_to_next
            and isinstance(event, Note)
            and last.tuplet is None
            and event.tuplet is None
            and time not in marks
            and _writable(last.duration + event.duration, max_dots)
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


REST_SHARE = Fraction(1, 2)
"""A rest at most this share of the note before it merges into it; notes
tied together count as one."""


def merge_rests(score: Score, *, bars: bool = True, max_dots: int = 1) -> Score:
    """A rest at most `REST_SHARE` of the note before it (with the notes
    tied into it) is held into it: into the whole tied chain at once if a
    single value writes it all and nothing falls at its ties, else into
    its last note. Not across a bar line if `bars`."""
    marks = _marks(score, bars=bars)
    melody: list[Event] = []
    starts: list[Fraction] = []
    time = Fraction(0)
    for event in score.melody:
        merged = (
            _with_rest(melody, starts, event, marks, max_dots)
            if isinstance(event, Rest) and time not in marks
            else None
        )
        if merged is None:
            melody.append(event)
            starts.append(time)
        else:
            first, note = merged
            del melody[first:], starts[first + 1 :]
            melody.append(note)
        time += event.duration
    return replace(score, melody=melody)


def drop_leading_rests(score: Score) -> Score:
    """Without the rests before the first note: the first bar line implies
    them. Everything moves back by their length; a chord set during them
    goes to the first note, bars in them go, other marks in them go to the
    start."""
    first = 0  # index of the first note
    while first < len(score.melody) and isinstance(score.melody[first], Rest):
        first += 1
    if first in (0, len(score.melody)):
        return score
    lead = sum((e.duration for e in score.melody[:first]), Fraction(0))

    def back(offset: Fraction) -> Fraction:
        return max(Fraction(0), offset - lead)

    moved = [replace(c, offset=back(c.offset)) for c in score.chords]
    at_start = [c for c in moved if c.offset == 0]
    # Of the chords pulled to the start, the last one is the one heard.
    chords = at_start[-1:] + [c for c in moved if c.offset > 0]
    return replace(
        score,
        melody=score.melody[first:],
        chords=chords,
        bars=[b - lead for b in score.bars if b >= lead],
        repeats=[replace(r, offset=back(r.offset)) for r in score.repeats],
        endings=[replace(e, offset=back(e.offset)) for e in score.endings],
        navigation=[replace(n, offset=back(n.offset)) for n in score.navigation],
    )


def _with_rest(
    melody: list[Event],
    starts: list[Fraction],
    rest: Rest,
    marks: set[Fraction],
    max_dots: int,
) -> tuple[int, Note] | None:
    """Where (index of its first event) and what the note that `rest`
    merges into becomes, if it does."""
    last = melody[-1] if melody else None
    if not isinstance(last, Note) or last.tied_to_next or rest.tuplet is not None:
        return None
    first = len(melody) - 1
    while first > 0 and _tied(melody[first - 1]):
        first -= 1
    if any(isinstance(e, Note) and e.tuplet is not None for e in melody[first:]):
        return None  # a tuplet keeps its notes
    held = sum((e.duration for e in melody[first:]), Fraction(0))
    if rest.duration > held * REST_SHARE:
        return None
    free = not any(t in marks for t in starts[first + 1 :])
    if free and _writable(held + rest.duration, max_dots):
        return first, replace(last, duration=held + rest.duration)
    if _writable(last.duration + rest.duration, max_dots):
        return len(melody) - 1, replace(last, duration=last.duration + rest.duration)
    return None


def _tied(event: Event) -> bool:
    return isinstance(event, Note) and event.tied_to_next


def _marks(score: Score, *, bars: bool) -> set[Fraction]:
    """Offsets where something else than the melody happens: events there
    must stay apart. Bar lines count if `bars`."""
    return {
        *(score.bars if bars else ()),
        *(c.offset for c in score.chords),
        *(r.offset for r in score.repeats),
        *(e.offset for e in score.endings),
        *(n.offset for n in score.navigation),
    }


def _writable(duration: Fraction, max_dots: int) -> bool:
    """Whether one value with at most `max_dots` dots writes `duration`."""
    try:
        _, dots = written_value(duration)
    except ValueError:
        return False
    return dots <= max_dots
