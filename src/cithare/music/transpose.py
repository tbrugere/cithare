"""Transposing a score into a key the zither can play.

A chord zither has a few preset major chords (C, G, D, A, E, F by
default). Each also gives its minor chord by lowering its third a
semitone (Am: C# becomes C), but then the major one is gone until the
string is tuned back. So a score is playable as is when every chord is
one of those majors or minors, and better when it needs few minors and no
chord in both forms.

`transpositions` tries the twelve keys, each at the lowest octave
where the melody fits on the strings: the sheet then sits where the
strings are longest, which leaves the most room below the cut line (a
semitone higher costs a string spacing times the wall's slope, about
14 mm by default). It ranks them: fewest unplayable chords, then
fewest chords in both forms, then fewest minors, then the lowest melody,
then the smallest shift.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace

from cithare.music.score import Chord, ChordChange, Note, PitchClass, Score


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
    both: tuple[PitchClass, ...]
    """Roots used both as major and minor: retune during the piece."""
    minors: tuple[Chord, ...]
    """Minor chords, each needing a string of its group lowered."""

    @property
    def cost(self) -> tuple[int, int, int]:
        return len(self.unplayable), len(self.both), len(self.minors)


def playability(chords: Sequence[Chord], groups: Sequence[PitchClass]) -> Playability:
    available = {g.semitone for g in groups}
    distinct = list(dict.fromkeys(c.triad() for c in chords))
    unplayable = tuple(c for c in distinct if c.root.semitone not in available)
    playable = [c for c in distinct if c.root.semitone in available]
    minor_roots = {c.root.semitone for c in playable if c.minor}
    major_roots = {c.root.semitone for c in playable if not c.minor}
    both = tuple(PitchClass.from_semitone(r) for r in sorted(minor_roots & major_roots))
    minors = tuple(c for c in playable if c.minor)
    return Playability(unplayable, both, minors)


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
    candidates: list[tuple[tuple[int, int, int, int, int], Transposition]] = []
    chords = [c.chord for c in score.chords]
    for key in range(12):
        shifts = [s for s in range(key - 48, key + 49, 12) if fits(s)]
        if not shifts:
            continue
        shift = min(shifts)
        p = playability([c + shift for c in chords], groups)
        candidates.append(((*p.cost, shift, abs(shift)), Transposition(shift, p)))
    return [t for _, t in sorted(candidates, key=lambda c: c[0])]
