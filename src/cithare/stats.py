"""What a run gives, in figures: `cithare --stats` prints it as YAML.

For whoever tunes the options, a person or an agent, without opening the
PDF: the key and why, each chord and what it asks of the player, the note
values left after the simplifications, the chord box; and hints,
the options worth trying.
"""

from collections import Counter
from fractions import Fraction
from typing import Any

from cithare.arrange import Arranged
from cithare.music.durations import NoteValue, written_value
from cithare.music.score import Chord, ChordKind, Note, Rest, Score
from cithare.music.transpose import Playability, lowered_string


def stats(read: Score, done: Arranged, *, automatic_key: bool) -> dict[str, Any]:
    """`read`: the score as read; `done`: as drawn."""
    score = done.score
    play = done.transposition.playability
    notes = score.notes()
    result: dict[str, Any] = {
        "title": score.title,
        "events": {
            "read": len(read.melody),
            "drawn": len(score.melody),
            "notes": len(notes),
            "rests": sum(isinstance(e, Rest) for e in score.melody),
            "tied_notes": sum(n.tied_to_next for n in notes),
        },
        "measures": len(score.bars),
        "key": {
            "transposed_by": done.transposition.semitones,
            "chosen": "automatically" if automatic_key else "by --transpose",
            "candidates": _candidates(done),
        },
        "range": {
            "lowest": min(n.pitch for n in notes).name_with_octave,
            "highest": max(n.pitch for n in notes).name_with_octave,
            "leftmost_string": done.sheet.leftmost.name_with_octave
            if done.sheet.leftmost
            else None,
        },
        "chords": _chords(score, play),
        "rhythm": _rhythm(score),
        "page": _page(done),
    }
    result["hints"] = _hints(result, score, play)
    return result


def failure(read: Score, error: Exception) -> dict[str, Any]:
    """When no layout fits (or the score cannot be drawn): what failed, and
    what to try."""
    measures = len(read.bars)
    hints = []
    if "does not fit on the page" in str(error):
        half = measures // 2
        hints.append(
            "the melody is too long for one sheet: split it with --measures, "
            f"e.g. --measures -{half} then --measures {half + 1}- (numbers "
            "as in the file, a pickup being 0)"
        )
    return {
        "title": read.title,
        "error": str(error),
        "events": {"read": len(read.melody)},
        "measures": measures,
        "hints": hints,
    }


def _candidates(done: Arranged) -> list[dict[str, Any]]:
    """The keys considered, best first, with what failed for those before
    the chosen one."""
    chosen = done.candidates.index(done.transposition)
    return [
        {
            "transposed_by": key.semitones,
            "not_on_instrument": [c.symbol for c in key.playability.unplayable],
            "on_melody_strings": [c.symbol for c in key.playability.on_strings],
            "layout": "too long for the page"
            if i < chosen
            else "chosen"
            if i == chosen
            else "not tried",
        }
        for i, key in enumerate(done.candidates)
    ]


def _chords(score: Score, play: Playability) -> list[dict[str, Any]]:
    """Each chord, in order of first appearance: how often, how long (in
    quarter notes), and what it asks of the player."""
    starts = [c.offset for c in score.chords]
    ends = [*starts[1:], score.duration] if starts else []
    changes: Counter[Chord] = Counter()
    held: dict[Chord, Fraction] = {}
    for change, end in zip(score.chords, ends, strict=True):
        chord = change.chord.triad()
        changes[chord] += 1
        held[chord] = held.get(chord, Fraction(0)) + end - change.offset
    total = score.duration
    return [
        {
            "chord": chord.symbol,
            "changes": changes[chord],
            "quarters": _number(held[chord]),
            "share": round(float(held[chord] / total), 2) if total else 0,
            "play": _play(chord, play),
        }
        for chord in changes
    ]


def _play(chord: Chord, play: Playability) -> str:
    if chord in play.unplayable:
        return "not on the instrument"
    if chord in play.on_strings:
        other = Chord(chord.root, ChordKind.MAJOR if chord.minor else ChordKind.MINOR)
        return f"on the melody strings ({other.symbol} has the group)"
    if chord in play.minors:
        before, after = lowered_string(chord)
        return f"group, {before} string lowered to {after}"
    return "group"


def _rhythm(score: Score) -> dict[str, Any]:
    """How many events of each written value, longest first."""
    values: Counter[tuple[NoteValue, int, bool]] = Counter()
    for event in score.melody:
        value, dots = written_value(event.duration, event.tuplet)
        values[value, dots, event.tuplet is not None] += 1
    ordered = sorted(
        values, key=lambda v: (-v[0].value * (2 - Fraction(1, 2 ** v[1])), v[2])
    )
    shortest = ordered[-1] if ordered else None
    return {
        "values": {_value_name(v): values[v] for v in ordered},
        "shortest": _value_name(shortest) if shortest else None,
        "most_frequent": _value_name(values.most_common(1)[0][0]) if values else None,
    }


def _value_name(value: tuple[NoteValue, int, bool]) -> str:
    base, dots, tuplet = value
    dotted = "double-dotted " if dots == 2 else "dotted " if dots else ""
    return dotted + base.name.lower() + (" (tuplet)" if tuplet else "")


def _page(done: Arranged) -> dict[str, Any]:
    """The chord box. (Not how full the page is: the layout stops
    compacting once the melody fits, so it always fills the page.)"""
    legend = done.layout.legend
    return {
        "chord_box": "none (no room)"
        if legend is None
        else "full"
        if legend.full
        else "compact (chords only)",
    }


def _hints(result: dict[str, Any], score: Score, play: Playability) -> list[str]:
    hints: list[str] = []
    values = Counter(
        written_value(n.duration, n.tuplet)[0]
        for n in score.melody
        if isinstance(n, Note)
    )
    if values and values.most_common(1)[0][0].value >= NoteValue.HALF.value:
        hints.append(
            "half notes or longer are the most frequent value: the beat may "
            "be the half note, try --halve-durations"
        )
    if result["events"]["tied_notes"]:
        hints.append(
            "tied notes are left, most likely across bar lines: --no-measures "
            "merges them"
        )
    if play.unplayable:
        names = ", ".join(c.symbol for c in play.unplayable)
        hints.append(
            f"{names} not on the instrument: another key (--transpose N), or "
            "other chord groups (cithare config --chords)"
        )
    if result["page"]["chord_box"].startswith("none"):
        hints.append("no room for the chord box: the chords are only on the notes")
    return hints


def _number(value: Fraction) -> int | float:
    return int(value) if value.denominator == 1 else round(float(value), 2)
