"""The chord box: the chords of the piece and, if there is room, how to
tune the zither for them.

Placed after everything else, like the chord labels: in the first free
spot, nearest the top left of the page (under the title), touching
nothing. With the notes (one chord a line) if it fits anywhere, else the
chords alone in a row; else not drawn, with a warning.
"""

import logging
from collections.abc import Sequence

from cithare.layout.geometry import Rect
from cithare.layout.marks import layout_obstacles
from cithare.layout.placed import Layout, Legend, LegendEntry
from cithare.layout.text import Font, ink_box
from cithare.layout.units import Q_, mm, to_mm
from cithare.music.score import Chord, PitchClass
from cithare.music.transpose import Playability, lowered_string

log = logging.getLogger(__name__)

CHORD_FONT = Font(bold=True, size=3.2)
NOTE_FONT = Font(size=3.0)
PAD = 1.5
"""Between the frame and the text, in mm."""
LINE = 4.5
"""Between baselines, in mm."""
GAP = 2.5
"""Between the chord and its note, or between chords in a row, in mm."""
ARROW = 3.0
"""Length of the arrow of a string to lower, in mm."""
ARROW_GAP = 0.8
"""Between the arrow and the string names, in mm."""
ARROW_RAISE = 1.1
"""Of the arrow above the baseline (half the height of the capitals)."""
ARROW_HEAD = 0.8
"""Length of the arrow's head strokes, in mm."""
STEP = 2.0
"""Between the positions tried, in mm."""


def legend_entries(
    chords: Sequence[Chord], groups: Sequence[PitchClass], p: Playability
) -> tuple[LegendEntry, ...]:
    """One entry a chord of `chords`, in the order of the instrument's
    groups (chords off the instrument last)."""
    order = [g.semitone for g in groups]
    seen = list(dict.fromkeys(chords))

    def rank(c: Chord) -> tuple[int, int]:
        group = c.root.semitone
        return (order.index(group) if group in order else len(order), seen.index(c))

    entries = []
    for chord in sorted(seen, key=rank):
        if chord in p.unplayable:
            note = "absent de la cithare"
        elif chord in p.on_strings:
            note = "cordes mélodiques"
        else:
            note = ""
        retune = lowered_string(chord) if chord in p.minors else None
        entries.append(LegendEntry(chord.symbol, note, retune))
    return tuple(entries)


type Arrow = tuple[float, float, float]
"""From x0 to x1, at height y, pointing right."""


def legend_texts(
    entries: Sequence[LegendEntry], full: bool
) -> tuple[Rect, list[tuple[str, Font, float, float]], list[Arrow]]:
    """The frame, each text (with its font and the start of its baseline)
    and the arrows of the strings to lower, relative to the top left
    corner of the box, in mm."""
    texts: list[tuple[str, Font, float, float]] = []
    arrows: list[Arrow] = []
    inks = [ink_box(e.chord, CHORD_FONT) for e in entries]
    ascent = -min(i.top for i in inks)
    if full:
        column = max(i.right for i in inks)
        width = column
        for k, e in enumerate(entries):
            y = PAD + ascent + k * LINE
            texts.append((e.chord, CHORD_FONT, PAD, y))
            x = PAD + column + GAP
            if e.note:
                texts.append((e.note, NOTE_FONT, x, y))
                x += ink_box(e.note, NOTE_FONT).right
            if e.retune is not None:
                before, after = e.retune
                texts.append((before, NOTE_FONT, x, y))
                x += ink_box(before, NOTE_FONT).right + ARROW_GAP
                arrows.append((x, x + ARROW, y - ARROW_RAISE))
                x += ARROW + ARROW_GAP
                texts.append((after, NOTE_FONT, x, y))
                x += ink_box(after, NOTE_FONT).right
            width = max(width, x - PAD)
        height = ascent + (len(entries) - 1) * LINE + max(i.bottom for i in inks)
    else:
        x = PAD
        for e, ink in zip(entries, inks, strict=True):
            texts.append((e.chord, CHORD_FONT, x, PAD + ascent))
            x += ink.right + GAP
        width = x - GAP - PAD
        height = ascent + max(i.bottom for i in inks)
    return Rect(0, 0, width + 2 * PAD, height + 2 * PAD), texts, arrows


def place_legend(
    entries: Sequence[LegendEntry], layout: Layout, top: float, bottom: float
) -> Legend | None:
    """The box in the first free spot from the top left (`top`, `bottom`:
    the room on the page, in mm)."""
    if not entries:
        return None
    obstacles = layout_obstacles(layout, top)
    left = to_mm(layout.sheet.string_x(1))
    width = to_mm(layout.sheet.page.width)
    for full in (True, False):
        box, _, _ = legend_texts(entries, full)
        spots = [
            (left + i * STEP, top + j * STEP)
            for i in range(int((width - box.right - left) / STEP) + 1)
            for j in range(int((bottom - box.bottom - top) / STEP) + 1)
        ]
        spots.sort(key=lambda s: (s[0] - left) + (s[1] - top))
        for x, y in spots:
            if obstacles.clear(box.shifted(x, y)):
                return Legend(tuple(entries), full, Q_(x, mm), Q_(y, mm))
    log.warning("no free room for the chord box")
    return None
