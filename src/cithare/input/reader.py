"""Reading scores with music21: MusicXML, ABC, and whatever else it parses.

Only the melody of one part is kept, with its chord symbols. Anything we
cannot represent yet (polyphony, grace notes, tuplets...) is reported: a
warning when it can be dropped, an `InputError` when it cannot.
"""

import logging
from fractions import Fraction
from pathlib import Path

from music21 import chord, converter, harmony, note, pitch, stream

from cithare.music.durations import split_duration
from cithare.music.score import (
    Chord,
    ChordChange,
    ChordKind,
    Event,
    Note,
    Pitch,
    PitchClass,
    Rest,
    Score,
    Step,
)

log = logging.getLogger(__name__)

_KINDS = {
    "major": ChordKind.MAJOR,
    "minor": ChordKind.MINOR,
    "dominant-seventh": ChordKind.SEVENTH,
    "minor-seventh": ChordKind.MINOR_SEVENTH,
}


class InputError(ValueError):
    pass


def read_score(path: Path, part: int = 0) -> Score:
    """Read the melody and chord symbols of part number `part` (from 0,
    counting only parts with notes)."""
    try:
        parsed = converter.parse(str(path))
    except Exception as e:  # music21 raises many unrelated exception types
        raise InputError(f"{path}: cannot read: {e}") from e
    parts = _parts(parsed)
    if not 0 <= part < len(parts):
        raise InputError(f"{path}: no part {part} (found {len(parts)})")
    if len(parts) > 1:
        log.warning("%s: %d parts, using part %d", path, len(parts), part)
    chosen = parts[part]
    try:
        melody = _melody(chosen)
    except InputError as e:
        raise InputError(f"{path}: {e}") from e
    end = sum((e.duration for e in melody), Fraction(0))
    score = Score(
        _title(parsed, path), melody, _chords(chosen, end), _bars(chosen, end)
    )
    score.validate()
    return score


def _parts(parsed: object) -> list[stream.Stream]:
    match parsed:
        case stream.Score():
            # An ABC file declaring "V:1" in its header and again in its body
            # gives an empty first part: skip parts without notes.
            return [p for p in parsed.parts if _has_notes(p)] or [parsed]
        case stream.Stream():
            return [parsed]
        case _:
            raise InputError(f"unexpected music21 result {type(parsed).__name__}")


def _has_notes(part: stream.Stream) -> bool:
    return any(not isinstance(n, harmony.ChordSymbol) for n in part.recurse().notes)


def _title(parsed: stream.Stream, path: Path) -> str:
    metadata = parsed.metadata
    if metadata is not None and metadata.title:
        return str(metadata.title)
    return path.stem


def _where(element: note.GeneralNote | harmony.ChordSymbol) -> str:
    measure = element.measureNumber
    return f"measure {measure}" if measure is not None else "unknown measure"


def _timed[T: note.GeneralNote](
    part: stream.Stream, cls: type[T]
) -> list[tuple[Fraction, T]]:
    """Elements of class `cls` with their offsets from the start of `part`,
    sorted. Unlike flatten(), this keeps elements in their measures, so
    messages can name the measure."""
    found = [
        (Fraction(e.getOffsetInHierarchy(part)), e)
        for e in part.recurse().getElementsByClass(cls)
    ]
    return sorted(found, key=lambda pair: pair[0])


def _pieces(duration: Fraction, element: note.GeneralNote) -> list[Fraction]:
    try:
        return split_duration(duration)
    except ValueError as e:
        raise InputError(
            f"{_where(element)}: duration {duration} cannot be written "
            "(tuplets and notes shorter than a 16th are not supported yet)"
        ) from e


def _bars(part: stream.Stream, end: Fraction) -> list[Fraction]:
    """Start of each measure (once, even across voices), before the end."""
    starts = {
        Fraction(m.getOffsetInHierarchy(part))
        for m in part.recurse().getElementsByClass(stream.Measure)
    }
    return sorted(o for o in starts if o < end)


def _melody(part: stream.Stream) -> list[Event]:
    melody: list[Event] = []
    time = Fraction(0)
    for offset, element in _timed(part, note.GeneralNote):
        if isinstance(element, harmony.ChordSymbol):
            continue
        duration = Fraction(element.quarterLength)
        if duration == 0:
            log.warning("%s: grace note dropped", _where(element))
            continue
        if offset < time:
            log.warning("%s: overlapping note dropped (polyphony)", _where(element))
            continue
        if offset > time:
            melody.extend(Rest(d) for d in _pieces(offset - time, element))
        match element:
            case note.Rest():
                melody.extend(Rest(d) for d in _pieces(duration, element))
            case note.Note() | chord.Chord():
                melody.extend(_notes(element, duration))
            case _:
                log.warning("%s: %s ignored", _where(element), type(element).__name__)
                continue
        time = offset + duration
    if not melody:
        raise InputError("no notes found")
    return melody


def _notes(element: note.Note | chord.Chord, duration: Fraction) -> list[Note]:
    if isinstance(element, chord.Chord):
        log.warning("%s: chord in the melody, keeping its top note", _where(element))
        top = max(element.pitches, key=lambda p: p.midi)
    else:
        top = element.pitch
    tied = element.tie is not None and element.tie.type in ("start", "continue")
    pieces = _pieces(duration, element)
    return [
        Note(d, Pitch(top.midi), tied_to_next=tied or i < len(pieces) - 1)
        for i, d in enumerate(pieces)
    ]


def _pitch_class(p: pitch.Pitch) -> PitchClass:
    alter = int(p.accidental.alter) if p.accidental is not None else 0
    return PitchClass(Step[p.step], alter)


def _chord(symbol: harmony.ChordSymbol) -> Chord | None:
    root = symbol.root()
    if root is None:
        log.warning("chord symbol %r without root ignored", symbol.figure)
        return None
    kind = _KINDS.get(symbol.chordKind)
    if kind is None:
        third = symbol.third
        minor = third is not None and (third.midi - root.midi) % 12 == 3
        kind = ChordKind.MINOR if minor else ChordKind.MAJOR
        log.warning(
            "chord %s (%s) not supported yet, written as %s",
            symbol.figure,
            symbol.chordKind,
            _pitch_class(root).name + kind.value,
        )
    return Chord(_pitch_class(root), kind)


def _chords(part: stream.Stream, end: Fraction) -> list[ChordChange]:
    changes: list[ChordChange] = []
    for offset, symbol in _timed(part, harmony.ChordSymbol):
        new = _chord(symbol)
        if new is None:
            continue
        if offset >= end:
            log.warning("chord %s after the last note ignored", symbol.figure)
            continue
        if changes and changes[-1].offset == offset:
            changes.pop()  # two symbols at the same time: keep the last
        if changes and changes[-1].chord == new:
            continue  # same chord again: no new label
        changes.append(ChordChange(offset, new))
    return changes
