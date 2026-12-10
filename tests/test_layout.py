import itertools
import math
import random
from fractions import Fraction
from pathlib import Path

import pytest

from cithare import get_argument_parser, main
from cithare.glyphs.symbols import bbox
from cithare.input.measures import MeasureRange
from cithare.input.reader import read_score
from cithare.layout.compact import (
    LayoutError,
    Style,
    _abscissae,
    _block_ends,
    _Compactor,
    _options,
    lay_out,
)
from cithare.layout.geometry import Rect, segment_hits_rect, segments_cross
from cithare.layout.instrument import Sheet
from cithare.layout.marks import (
    BAR_LENGTH,
    annotation_parts,
    core_rect,
    symbol_rect,
)
from cithare.layout.placed import Layout
from cithare.layout.text import ink_box
from cithare.layout.units import Q_, mm, to_mm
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
    Sign,
)

DATA = Path(__file__).parent / "data"


def boxes(layout: Layout) -> list[Rect]:
    space = to_mm(layout.staff_space)
    out: list[Rect] = []
    for p in layout.placed:
        b = bbox(p.symbol)
        x, y = to_mm(p.x), to_mm(p.y)
        out.append(
            Rect(
                b.left * space, b.top * space, b.right * space, b.bottom * space
            ).shifted(x, y)
        )
    return out


def check_invariants(layout: Layout) -> None:
    rects = boxes(layout)
    for a, b in itertools.combinations(rects, 2):
        assert not a.overlaps(b)
    points = [(to_mm(p.x), to_mm(p.y)) for p in layout.placed]
    segments = list(itertools.pairwise(points))
    for (i, s), (j, t) in itertools.combinations(enumerate(segments), 2):
        assert not segments_cross(*s, *t), (i, j)
    for i, (a, b) in enumerate(segments):
        for k, r in enumerate(rects):
            if k not in (i, i + 1):
                assert not segment_hits_rect(a, b, r), (i, k)
    # No line through a chord label, even its own ends'.
    labels = [
        ink_box(label.text, layout.chord_font).shifted(to_mm(label.x), to_mm(label.y))
        for label in layout.labels
    ]
    for i, (a, b) in enumerate(segments):
        for label in labels:
            assert not segment_hits_rect(a, b, label), (i, label)
    for label in labels:  # nor on a glyph, nor on another label
        assert not any(label.overlaps(r) for r in rects), label
    for a, b in itertools.combinations(labels, 2):
        assert not a.overlaps(b), (a, b)
    # Nothing in the part cut away, nor off the page sideways.
    width = to_mm(layout.sheet.page.width)
    for r in [*rects, *labels]:
        assert r.left >= 0 and r.right <= width, r
        for x in (r.left, r.right):
            assert r.top >= to_mm(layout.sheet.wall_y(Q_(x, mm))) - 1e-6, r


@pytest.mark.parametrize("name", ["tune.abc", "tune.musicxml"])
def test_fixtures_lay_out_cleanly(name: str) -> None:
    score = read_score(DATA / name)
    leftmost = min(n.pitch for n in score.notes())
    sheet = Sheet(leftmost=leftmost)
    layout = lay_out(score, sheet)
    assert len(layout.placed) == len(score.melody)
    assert len(layout.labels) == len(score.chords)
    check_invariants(layout)
    for p in layout.placed:
        if isinstance(p.event, Note):
            assert to_mm(p.x) == pytest.approx(to_mm(sheet.note_x(p.event.pitch)))


def test_scale_up_and_down() -> None:
    scale = [Note(Fraction(1), Pitch(60 + d)) for d in (0, 2, 4, 5, 7, 9, 11, 12)]
    layout = lay_out(Score("scale", [*scale, *reversed(scale)]), Sheet())
    check_invariants(layout)


def test_max_rise_is_respected() -> None:
    style = Style(max_rise=Q_(2.0, mm))
    layout = lay_out(random_walk(40, 2), Sheet(), style)
    check_invariants(layout)
    ys = [to_mm(p.y) for p in layout.placed]
    assert all(b >= a - 2.0 - 1e-6 for a, b in itertools.pairwise(ys))


def test_repeated_notes_stack() -> None:
    d = Note(Fraction(1), Pitch(62))
    layout = lay_out(Score("rep", [d, d, d]), Sheet())
    xs = {to_mm(p.x) for p in layout.placed}
    ys = [to_mm(p.y) for p in layout.placed]
    assert len(xs) == 1
    assert ys == sorted(ys) and len(set(ys)) == 3


def test_rest_between_its_neighbours() -> None:
    melody: list[Event] = [
        Note(Fraction(1), Pitch(60)),
        Rest(Fraction(1)),
        Note(Fraction(1), Pitch(64)),
    ]
    layout = lay_out(Score("r", melody), Sheet())
    x0, xr, x1 = (to_mm(p.x) for p in layout.placed)
    assert xr == pytest.approx((x0 + x1) / 2)


def test_overflow_is_an_error() -> None:
    melody: list[Event] = [Note(Fraction(1), Pitch(60)) for _ in range(200)]
    with pytest.raises(LayoutError, match="does not fit"):
        lay_out(Score("long", melody), Sheet())


def test_note_off_the_sheet_is_an_error() -> None:
    with pytest.raises(LayoutError, match="not on the sheet"):
        lay_out(Score("high", [Note(Fraction(1), Pitch(100))]), Sheet())


def test_cli_end_to_end(tmp_path: Path) -> None:
    out = tmp_path / "tune.pdf"
    main(
        DATA / "tune.abc",
        out,
        None,
        None,
        0,
        None,
        None,
        False,
        False,
        False,
        False,
        False,
        False,
    )
    assert out.read_bytes().startswith(b"%PDF")


def test_cli_measures(tmp_path: Path) -> None:
    arguments = get_argument_parser().parse_args(
        ["tune.abc", "out.pdf", "--measures", "2-"]
    )
    assert arguments.measures == MeasureRange(2, None)
    out = tmp_path / "tune.pdf"
    main(
        DATA / "tune.abc",
        out,
        None,
        None,
        0,
        MeasureRange(2, 4),
        None,
        False,
        False,
        False,
        False,
        False,
        False,
    )
    assert out.read_bytes().startswith(b"%PDF")
    with pytest.raises(SystemExit, match="no measure 9-"):
        main(
            DATA / "tune.abc",
            out,
            None,
            None,
            0,
            MeasureRange(9, None),
            None,
            False,
            False,
            False,
            False,
            False,
            False,
        )


def test_cli_rhythm_options() -> None:
    parse = get_argument_parser().parse_args
    arguments = parse(["t.abc", "o.pdf", "--no-simplify-rhythm"])
    assert arguments.no_simplify_rhythm and not arguments.keep_ties
    arguments = parse(["t.abc", "o.pdf", "--keep-rests"])
    assert arguments.keep_rests and not arguments.no_simplify_rhythm


def test_cli_reports_errors(tmp_path: Path) -> None:
    with pytest.raises(SystemExit, match=r"does not exist|cannot read"):
        main(
            tmp_path / "missing.abc",
            tmp_path / "x.pdf",
            None,
            None,
            0,
            None,
            None,
            False,
            False,
            False,
            False,
            False,
            False,
        )


def random_walk(n: int, seed: int) -> Score:
    rng = random.Random(seed)
    scale = [0, 2, 4, 5, 7, 9, 11, 12, 14, 16]
    i = 2
    melody: list[Event] = []
    for _ in range(n):
        i = max(0, min(len(scale) - 1, i + rng.choice([-2, -1, -1, 0, 1, 1, 2])))
        duration = Fraction(rng.choice([1, 1, 1, 2]), rng.choice([1, 1, 2]))
        melody.append(Note(duration, Pitch(60 + scale[i])))
    return Score("walk", melody)


@pytest.mark.parametrize("seed", [1, 4, 7, 10])
def test_random_walks_fit(seed: int) -> None:
    """60-note random walks. The first greedy version got stuck on 10 of
    these 11 seeds (a note rising into a pocket closed by earlier lines);
    compaction never does, and seeds 4 and 7 check the per-sweep move
    limit (fully free sweeps overflow the page on them)."""
    layout = lay_out(random_walk(60, seed), Sheet())
    check_invariants(layout)


@pytest.mark.parametrize("seed", [3, 5])
def test_random_walks_with_chords_fit(seed: int) -> None:
    """Chord labels every few notes: no line through them, even their own
    note's lines."""
    walk = random_walk(50, seed)
    rng = random.Random(seed)
    roots = [PitchClass.parse(n) for n in ("C", "F", "G", "A", "D")]
    offsets = itertools.accumulate((e.duration for e in walk.melody), initial=0)
    chords = [
        ChordChange(Fraction(o), Chord(rng.choice(roots), rng.choice(KINDS)))
        for k, o in enumerate(list(offsets)[:-1])
        if k % 3 == 0
    ]
    layout = lay_out(Score("chords", walk.melody, chords), Sheet())
    assert len(layout.labels) == len(chords)
    check_invariants(layout)


KINDS = (ChordKind.MAJOR, ChordKind.MINOR)


def test_block_ends() -> None:
    quarter = Note(Fraction(1), Pitch(60))
    half = Note(Fraction(2), Pitch(62))
    # 2/4: measures start at events 0, 2, 3, 5; phrase of 2 measures.
    melody: list[Event] = [quarter, quarter, half, quarter, quarter, half]
    score = Score("b", melody, bars=[Fraction(2 * k) for k in range(4)])
    assert _block_ends(score, phrase=2) == {
        0: [6, 3, 2],
        2: [6, 5, 3],
        3: [6, 5],
        5: [6],
    }


@pytest.mark.parametrize("seed", [2, 4])
def test_fixed_point_has_no_higher_free_place(seed: int) -> None:
    """At the end, the forbidden intervals left no free place: a fine brute
    force search with the exact tests finds no valid height above any
    event (by more than the minimal move)."""
    score = random_walk(30, seed)
    sheet, style = Sheet(), Style(max_move=None)
    space, pad = to_mm(style.staff_space), to_mm(style.padding)
    xs = _abscissae(score.melody, sheet)
    options = [_options(e, space, pad) for e in score.melody]
    c = _Compactor(sheet, style, xs, options)
    c.start()
    while c.sweep():
        pass
    step = to_mm(style.step)
    for i in range(len(xs)):
        y = c.ys[i] - step - 0.01
        while y > c.top:
            for option in options[i]:
                assert c._conflict(i, option, y) is not None, (i, y, c.ys[i])
            y -= 0.05


def test_bar_lines_on_the_links() -> None:
    score = read_score(DATA / "tune.abc")
    layout = lay_out(score, Sheet(leftmost=min(n.pitch for n in score.notes())))
    offsets = score.offsets()
    # 3/4, seven measures: no bar line at the start.
    assert len(layout.bars) == 6
    space = to_mm(layout.staff_space)
    for bar, start in zip(layout.bars, score.bars[1:], strict=True):
        i = offsets.index(start)
        a, b = layout.placed[i - 1], layout.placed[i]
        ax, ay, bx, by = (to_mm(v) for v in (a.x, a.y, b.x, b.y))
        x, y = to_mm(bar.x), to_mm(bar.y)
        # On the line from a to b, outside both heads, across the line.
        cross = (bx - ax) * (y - ay) - (by - ay) * (x - ax)
        assert cross == pytest.approx(0, abs=1e-6)
        assert min(ay, by) < y < max(ay, by)
        for r in (core_rect(a, space), core_rect(b, space)):
            assert not (r.left < x < r.right and r.top < y < r.bottom)
        assert bar.angle == pytest.approx(math.degrees(math.atan2(by - ay, bx - ax)))


def test_bar_lines_need_two_events() -> None:
    d = Note(Fraction(2), Pitch(62))
    # Bars at the start and inside the last note: none drawn.
    layout = lay_out(Score("one", [d], bars=[Fraction(0), Fraction(1)]), Sheet())
    assert layout.bars == []
    # Stacked notes: a horizontal bar line between the heads, clear of the
    # lower note's stem (above its tip).
    layout = lay_out(Score("two", [d, d], bars=[Fraction(0), Fraction(2)]), Sheet())
    (bar,) = layout.bars
    space = to_mm(layout.staff_space)
    top, bottom = (core_rect(p, space) for p in layout.placed)
    assert bar.angle == pytest.approx(90)
    assert top.bottom < to_mm(bar.y) < bottom.top
    x, y, half = to_mm(bar.x), to_mm(bar.y), BAR_LENGTH * space / 2
    for p in layout.placed:
        rect = symbol_rect(p, space)
        assert not segment_hits_rect((x - half, y), (x + half, y), rect)


def test_repeat_signs_and_ending_numbers() -> None:
    score = read_score(DATA / "repeats.abc")
    layout = lay_out(score, Sheet(leftmost=min(n.pitch for n in score.notes())))
    signs = [(b.repeat_start, b.repeat_end) for b in layout.bars]
    # Bars at 2, 4, ... 16, plus the repeats at 0 and 18.
    assert len(signs) == 10
    assert signs[0] == (True, False)  # above the first note
    assert signs[4] == (False, True)  # offset 8, end of the first ending
    assert signs[5] == (True, False)  # offset 10
    assert signs[-1] == (False, True)  # below the last note
    assert signs.count((False, False)) == 6
    space = to_mm(layout.staff_space)
    first, last = layout.placed[0], layout.placed[-1]
    assert to_mm(layout.bars[0].y) < symbol_rect(first, space).top
    assert to_mm(layout.bars[-1].y) > symbol_rect(last, space).bottom
    assert layout.bars[0].angle == layout.bars[-1].angle == 90

    assert [a.text for a in layout.annotations] == ["1.", "2."]
    check_annotations(layout)


def check_annotations(layout: Layout) -> None:
    """Annotations touch no event, no line, and no other annotation."""
    space = to_mm(layout.staff_space)
    points = [(to_mm(p.x), to_mm(p.y)) for p in layout.placed]
    seen: list[Rect] = []
    for a in layout.annotations:
        box, _ = annotation_parts(a.text, a.sign, space)
        box = box.shifted(to_mm(a.x), to_mm(a.y))
        assert not any(box.overlaps(r) for r in [*boxes(layout), *seen])
        assert not any(
            segment_hits_rect(p, q, box) for p, q in itertools.pairwise(points)
        )
        seen.append(box)


def test_navigation_next_to_its_event() -> None:
    score = read_score(DATA / "navigation.musicxml")
    layout = lay_out(score, Sheet(leftmost=min(n.pitch for n in score.notes())))
    found = [(a.text, a.sign) for a in layout.annotations]
    assert found == [
        ("1.", None),
        ("2.", None),
        ("", Sign.SEGNO),
        ("To Coda", Sign.CODA),
        ("D.S. al Coda", None),
        ("", Sign.CODA),
        ("D.C. al Fine", None),
        ("Fine", None),
    ]
    check_annotations(layout)
    # "D.S. al Coda" follows the A (event 5), the coda sign marks C5 (6).
    space = to_mm(layout.staff_space)
    rects = boxes(layout)
    for k, event in ((4, 5), (5, 6)):
        a = layout.annotations[k]
        box, _ = annotation_parts(a.text, a.sign, space)
        box = box.shifted(to_mm(a.x), to_mm(a.y))
        near = rects[event].grown(1.0)
        assert box.right >= near.left and box.left <= near.right
        assert box.bottom >= near.top and box.top <= near.bottom
