"""Transposing a score into a key the zither can play.

A chord zither has a few preset major chords (C, G, D, A, E, F by
default). Each also gives its minor chord by lowering its third a
semitone (Am: C# becomes C), but then the major one is gone until the
string is tuned back. So a score is playable as is when every chord is
one of those majors or minors. For
a root used in both forms (A and Am), the group is tuned for the more
frequent one and the other is played on the melody strings, in any key
since transposing keeps it.

`transpositions` tries the twelve keys, each at the lowest octave
where the melody fits on the strings: the sheet then sits where the
strings are longest, which leaves the most room below the cut line (a
semitone higher costs a string spacing times the wall's slope, about
14 mm by default). It ranks them: fewest unplayable chords, then
the shortest time they sound, then the lowest melody, then the smallest
shift. Nothing else depends on the key: transposing keeps the minor
chords and the roots used in both forms, it only moves some of them
among the unplayable ones.
"""

from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from fractions import Fraction

from cithare.music.score import (
    Chord,
    ChordChange,
    ChordKind,
    Note,
    PitchClass,
    Score,
)


def simplify_chords(score: Score) -> Score:
    """Sevenths written as plain triads (G7 -> G, Am7 -> Am), as on the
    zither; repeated chords merged."""
    changes: list[ChordChange] = []
    for change in score.chords:
        chord = change.chord.triad()
        if changes and changes[-1].chord == chord:
            continue
        changes.append(ChordChange(change.offset, chord))
    return replace(score, chords=changes)


def transpose(score: Score, semitones: int) -> Score:
    melody = [
        replace(e, pitch=e.pitch + semitones) if isinstance(e, Note) else e
        for e in score.melody
    ]
    chords = [ChordChange(c.offset, c.chord + semitones) for c in score.chords]
    return replace(score, melody=melody, chords=chords)


@dataclass(frozen=True)
class Playability:
    """What a set of chords asks of the instrument."""

    unplayable: tuple[Chord, ...]
    """Chords whose root is not one of the instrument's groups."""
    on_strings: tuple[Chord, ...]
    """For a root used both as major and minor (A and Am), the rarer form:
    its group is tuned for the other one, so it is played on the melody
    strings, as on a harp (retuning during the piece is not practical)."""
    minors: tuple[Chord, ...]
    """Minor chords played with their group, which needs a string lowered."""


def playability(chords: Sequence[Chord], groups: Sequence[PitchClass]) -> Playability:
    """`chords`: every chord change, so that their counts tell which form
    of a root used both ways is the rarer one."""
    available = {g.semitone for g in groups}
    triads = [c.triad() for c in chords]
    count = Counter(triads)
    distinct = list(count)
    unplayable = tuple(c for c in distinct if c.root.semitone not in available)
    playable = [c for c in distinct if c.root.semitone in available]
    on_strings: list[Chord] = []
    for c in playable:
        other = Chord(c.root, ChordKind.MAJOR if c.minor else ChordKind.MINOR)
        if other in count and (count[c], c.minor) < (count[other], other.minor):
            on_strings.append(c)  # rarer; on a tie, the major goes on strings
    grouped = [c for c in playable if c not in on_strings]
    minors = tuple(c for c in grouped if c.minor)
    return Playability(unplayable, tuple(on_strings), minors)


def lowered_string(minor: Chord) -> tuple[str, str]:
    """The string to lower for a minor chord, before and after, with the
    zither's sharp names: Am -> ("C#", "C")."""
    third = minor.root.semitone + 4
    return _sharp(third), _sharp(third - 1)


_SHARPS = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


def _sharp(semitone: int) -> str:
    return _SHARPS[semitone % 12]


@dataclass(frozen=True)
class Transposition:
    semitones: int
    playability: Playability


def transpositions(
    score: Score, groups: Sequence[PitchClass], fits: Callable[[int], bool]
) -> list[Transposition]:
    """One shift per key, in semitones, best first; `fits(shift)` tells
    whether the shifted melody fits on the strings. Empty if none fits."""
    candidates: list[tuple[tuple[int, Fraction, int, int], Transposition]] = []
    held = _held(score)
    for key in range(12):
        shifts = [s for s in range(key - 48, key + 49, 12) if fits(s)]
        if not shifts:
            continue
        shift = min(shifts)
        p = playability([c + shift for c, _ in held], groups)
        bad = {c.triad() for c in p.unplayable}
        time = sum((d for c, d in held if (c + shift).triad() in bad), Fraction(0))
        cost = (len(p.unplayable), time, shift, abs(shift))
        candidates.append((cost, Transposition(shift, p)))
    return [t for _, t in sorted(candidates, key=lambda c: c[0])]


def _held(score: Score) -> list[tuple[Chord, Fraction]]:
    """Each chord change, with how long it lasts (until the next one, or
    the end of the melody)."""
    end = sum((e.duration for e in score.melody), Fraction(0))
    starts = [c.offset for c in score.chords]
    if not starts:
        return []
    return [
        (c.chord, stop - c.offset)
        for c, stop in zip(score.chords, [*starts[1:], end], strict=True)
    ]
