"""Reading scores with music21: MusicXML, ABC, and whatever else it parses.

Only the melody of one part is kept, with its chord symbols, bars, repeat
signs and endings (not expanded), segno, coda and jumps (MusicXML only:
music21 drops them from ABC). Anything we
cannot represent yet (polyphony, grace notes, nested tuplets...) is reported: a
warning when it can be dropped, an `InputError` when it cannot.
"""

import logging
from fractions import Fraction
from pathlib import Path

from music21 import (
    bar,
    chord,
    converter,
    harmony,
    note,
    pitch,
    repeat,
    spanner,
    stream,
)

from cithare.input.measures import MeasureRange
from cithare.music.durations import Tuplet, split_duration
from cithare.music.score import (
    Chord,
    ChordChange,
    ChordKind,
    Ending,
    Event,
    Navigation,
    Note,
    Pitch,
    PitchClass,
    Repeat,
    RepeatBar,
    Rest,
    Score,
    Sign,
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


type _Window = tuple[Fraction, Fraction]
"""Start and end of the measures to read, in quarter notes from the start
of the part."""


def read_score(
    path: Path, part: int = 0, measures: MeasureRange | None = None
) -> Score:
    """Read the melody and chord symbols of part number `part` (from 0,
    counting only parts with notes), in `measures` only if given: offsets
    then start from the first selected measure. The written measures are
    read, repeats are not expanded."""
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
        window = None if measures is None else _window(chosen, measures)
        melody = _melody(chosen, window)
    except InputError as e:
        raise InputError(f"{path}: {e}") from e
    end = sum((e.duration for e in melody), Fraction(0))
    score = Score(
        _title(parsed, path),
        melody,
        _chords(chosen, end, window),
        _bars(chosen, end, window),
        _repeats(chosen, end, window),
        _endings(chosen, end, window),
        _navigation(chosen, end, window),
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
    # bestTitle: the title, else the movement's name (where music21 puts a
    # MusicXML <movement-title> alone, or with <work-title>); without
    # either, music21 names the movement after the file.
    title = metadata.bestTitle if metadata is not None else None
    if title and title != path.name:
        return str(title)
    return path.stem


def _where(element: note.GeneralNote | harmony.ChordSymbol) -> str:
    measure = element.measureNumber
    return f"measure {measure}" if measure is not None else "unknown measure"


def _window(part: stream.Stream, measures: MeasureRange) -> _Window:
    all_measures = list(part.recurse().getElementsByClass(stream.Measure))
    if not all_measures:
        raise InputError("no measures in the score, cannot select some")
    # music21 numbers the first measure of an ABC file 0 even when it is
    # complete; count it as 1, as people do, and keep 0 for pickups.
    first = all_measures[0]
    shift = int(
        first.number == 0 and first.quarterLength == first.barDuration.quarterLength
    )
    found = [
        (
            m.number + shift,
            Fraction(m.getOffsetInHierarchy(part)),
            Fraction(m.quarterLength),
        )
        for m in all_measures
    ]
    chosen = [(o, o + length) for n, o, length in found if n in measures]
    if not chosen:
        numbers = [n for n, _, _ in found]
        raise InputError(
            f"no measure {measures} (the score has measures "
            f"{min(numbers)} to {max(numbers)})"
        )
    return min(o for o, _ in chosen), max(e for _, e in chosen)


def _timed[T: note.GeneralNote](
    part: stream.Stream, cls: type[T], window: _Window | None = None
) -> list[tuple[Fraction, T]]:
    """Elements of class `cls` with their offsets from the start of `part`,
    sorted. Unlike flatten(), this keeps elements in their measures, so
    messages can name the measure.

    With a `window`, only elements starting in it, offsets from its start."""
    found = [
        (Fraction(e.getOffsetInHierarchy(part)), e)
        for e in part.recurse().getElementsByClass(cls)
    ]
    if window is not None:
        start, end = window
        found = [(o - start, e) for o, e in found if start <= o < end]
    return sorted(found, key=lambda pair: pair[0])


def _pieces(
    duration: Fraction, element: note.GeneralNote, tuplet: Tuplet | None = None
) -> list[Fraction]:
    """Durations of the tied notes writing `duration`, in `tuplet` if any."""
    ratio = Fraction(1) if tuplet is None else Fraction(tuplet[0], tuplet[1])
    try:
        return [d / ratio for d in split_duration(duration * ratio)]
    except ValueError as e:
        raise InputError(
            f"{_where(element)}: duration {duration} cannot be written "
            "(notes shorter than a 16th are not supported yet)"
        ) from e


def _tuplet(element: note.GeneralNote) -> Tuplet | None:
    """The tuplet `element` is in, as (actual, normal) notes."""
    tuplets = element.duration.tuplets
    if not tuplets:
        return None
    if len(tuplets) > 1:
        raise InputError(f"{_where(element)}: nested tuplets are not supported")
    t = tuplets[0]
    return (int(t.numberNotesActual), int(t.numberNotesNormal))


def _bars(part: stream.Stream, end: Fraction, window: _Window | None) -> list[Fraction]:
    """Start of each measure (once, even across voices), before the end."""
    starts = {
        Fraction(m.getOffsetInHierarchy(part))
        for m in part.recurse().getElementsByClass(stream.Measure)
    }
    if window is not None:
        start, stop = window
        starts = {o - start for o in starts if start <= o < stop}
    return sorted(o for o in starts if o < end)


def _in_window(offset: Fraction, window: _Window | None) -> Fraction | None:
    """`offset` from the start of the window, None if outside (its end
    included: a closing bar line)."""
    if window is None:
        return offset
    start, stop = window
    return offset - start if start <= offset <= stop else None


def _repeats(
    part: stream.Stream, end: Fraction, window: _Window | None
) -> list[RepeatBar]:
    """Repeat signs on the measures' bar lines, within the melody."""
    found: list[RepeatBar] = []
    for measure in part.recurse().getElementsByClass(stream.Measure):
        for barline in (measure.leftBarline, measure.rightBarline):
            if not isinstance(barline, bar.Repeat):
                continue
            # A right bar line's offset is the end of its measure.
            offset = _in_window(Fraction(barline.getOffsetInHierarchy(part)), window)
            if offset is None:
                continue
            if offset > end:
                log.warning("repeat sign after the last note ignored")
                continue
            kind = Repeat.START if barline.direction == "start" else Repeat.END
            found.append(RepeatBar(offset, kind))
    # Sorted by offset, an end before a start (:‖:); once each.
    order = {Repeat.END: 0, Repeat.START: 1}
    return sorted(set(found), key=lambda r: (r.offset, order[r.repeat]))


def _endings(
    part: stream.Stream, end: Fraction, window: _Window | None
) -> list[Ending]:
    """Where each first, second... ending starts."""
    found: list[Ending] = []
    for bracket in part.spannerBundle.getByClass(spanner.RepeatBracket):
        first = bracket.getFirst()
        if first is None:
            continue
        offset = _in_window(Fraction(first.getOffsetInHierarchy(part)), window)
        if offset is not None and offset < end:
            found.append(Ending(offset, str(bracket.number)))
    return sorted(found, key=lambda e: e.offset)


def _navigation_mark(
    offset: Fraction, mark: repeat.RepeatExpression
) -> Navigation | None:
    text = str(mark.getText() or "").strip()
    match mark:
        case repeat.Segno():
            return Navigation(offset, "", Sign.SEGNO)
        case repeat.Coda() if text.lower() in ("", "coda"):
            return Navigation(offset, "", Sign.CODA)  # where the coda starts
        case repeat.Coda():
            return Navigation(offset, text, Sign.CODA, at_end=True)  # "To Coda"
        case repeat.Fine() | repeat.RepeatExpressionCommand() if text:
            return Navigation(offset, text, at_end=True)
        case _:
            log.warning("%s %r ignored", type(mark).__name__, text)
            return None


def _navigation(
    part: stream.Stream, end: Fraction, window: _Window | None
) -> list[Navigation]:
    """Segno, coda and written jumps. music21 recognises them in MusicXML
    (`<segno/>`, `<coda/>`, words like "D.C. al Fine"), not in ABC."""
    found: list[Navigation] = []
    for mark in part.recurse().getElementsByClass(repeat.RepeatExpression):
        offset = _in_window(Fraction(mark.getOffsetInHierarchy(part)), window)
        if offset is None:
            continue
        nav = _navigation_mark(offset, mark)
        if nav is None:
            continue
        if offset > end or (offset == end and not nav.at_end):
            log.warning("%r after the last note ignored", nav.text or nav.sign)
            continue
        found.append(nav)
    return sorted(found, key=lambda n: n.offset)


def _melody(part: stream.Stream, window: _Window | None) -> list[Event]:
    melody: list[Event] = []
    time = Fraction(0)
    for offset, element in _timed(part, note.GeneralNote, window):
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
                tuplet = _tuplet(element)
                melody.extend(
                    Rest(d, tuplet) for d in _pieces(duration, element, tuplet)
                )
            case note.Note() | chord.Chord():
                melody.extend(_notes(element, duration))
            case _:
                log.warning("%s: %s ignored", _where(element), type(element).__name__)
                continue
        time = offset + duration
    if not any(isinstance(e, Note) for e in melody):
        raise InputError("no notes found")
    match melody[-1]:
        case Note(tied_to_next=True) as last:
            # Tied past the end, into a measure that was not selected.
            melody[-1] = Note(last.duration, last.pitch)
        case _:
            pass
    return melody


def _notes(element: note.Note | chord.Chord, duration: Fraction) -> list[Note]:
    if isinstance(element, chord.Chord):
        log.warning("%s: chord in the melody, keeping its top note", _where(element))
        top = max(element.pitches, key=lambda p: p.midi)
    else:
        top = element.pitch
    tied = element.tie is not None and element.tie.type in ("start", "continue")
    tuplet = _tuplet(element)
    pieces = _pieces(duration, element, tuplet)
    return [
        Note(d, Pitch(top.midi), tied or i < len(pieces) - 1, tuplet)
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


def _chords(
    part: stream.Stream, end: Fraction, window: _Window | None
) -> list[ChordChange]:
    """Chord changes before `end`. With a `window`, the chord in effect at
    its start, if set before, is carried to its start."""
    timed = _timed(part, harmony.ChordSymbol)
    if window is not None:
        start, stop = window
        before = [(Fraction(0), s) for o, s in timed if o < start][-1:]
        timed = before + [(o - start, s) for o, s in timed if start <= o < stop]
    changes: list[ChordChange] = []
    for offset, symbol in timed:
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
