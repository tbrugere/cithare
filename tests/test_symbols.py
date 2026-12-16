from fractions import Fraction

import pytest

from cithare.glyphs import smufl, symbols
from cithare.glyphs.symbols import NoteSymbol, RestSymbol, Symbol, bbox
from cithare.music.durations import NoteValue, split_duration, written_value

ALL_SYMBOLS: list[Symbol] = [
    *(symbols.dotted(n, d) for n in symbols.NOTES for d in range(3)),
    *(symbols.dotted(r, d) for r in symbols.RESTS for d in range(3)),
]


@pytest.mark.parametrize(
    ("duration", "expected"),
    [
        (Fraction(4), (NoteValue.WHOLE, 0)),
        (Fraction(3), (NoteValue.HALF, 1)),
        (Fraction(7, 2), (NoteValue.HALF, 2)),
        (Fraction(3, 2), (NoteValue.QUARTER, 1)),
        (Fraction(3, 4), (NoteValue.EIGHTH, 1)),
        (Fraction(1, 4), (NoteValue.SIXTEENTH, 0)),
    ],
)
def test_written_value(duration: Fraction, expected: tuple[NoteValue, int]) -> None:
    assert written_value(duration) == expected


@pytest.mark.parametrize("duration", [Fraction(5), Fraction(5, 4), Fraction(1, 8)])
def test_unwritable(duration: Fraction) -> None:
    with pytest.raises(ValueError):
        written_value(duration)


@pytest.mark.parametrize("s", ALL_SYMBOLS)
def test_bbox_contains_reference_point(s: Symbol) -> None:
    b = bbox(s)
    assert b.left < 0 < b.right
    assert b.top < 0 < b.bottom


def test_note_stem_goes_up_on_the_right() -> None:
    """The stem starts at the head's stemUpSE anchor (relative to the head
    centre, which is the reference point) and is DEFAULT_STEM long."""
    b = bbox(symbols.QUARTER_NOTE)
    head = smufl.NOTEHEAD_BLACK
    centre_y = (head.bbox.top + head.bbox.bottom) / 2
    anchor = head.anchors["stemUpSE"]
    assert b.top == pytest.approx(anchor.y - centre_y - symbols.DEFAULT_STEM)
    assert b.bottom == pytest.approx(head.bbox.bottom - centre_y)
    assert b.right == pytest.approx(anchor.x - (head.bbox.left + head.bbox.right) / 2)


def test_dots_widen_to_the_right() -> None:
    plain, dotted = (
        bbox(symbols.QUARTER_NOTE),
        bbox(symbols.dotted(symbols.QUARTER_NOTE)),
    )
    assert dotted.left == plain.left
    assert dotted.right > plain.right


def test_horizontal_rest_is_wider_than_tall() -> None:
    up, lying = bbox(symbols.QUARTER_REST), bbox(symbols.HORIZONTAL_QUARTER_REST)
    assert up.bottom - up.top > up.right - up.left
    assert lying.right - lying.left == pytest.approx(up.bottom - up.top)
    assert lying.bottom - lying.top == pytest.approx(up.right - up.left)


def test_kinds() -> None:
    assert isinstance(symbols.EIGHTH_NOTE, NoteSymbol)
    assert symbols.EIGHTH_NOTE.flag is smufl.FLAG_8TH_UP
    assert symbols.WHOLE_NOTE.stem_length is None
    assert isinstance(symbols.HORIZONTAL_QUARTER_REST, RestSymbol)


@pytest.mark.parametrize(
    ("duration", "parts"),
    [
        (Fraction(1), [Fraction(1)]),
        (Fraction(5), [Fraction(4), Fraction(1)]),
        (Fraction(9, 2), [Fraction(4), Fraction(1, 2)]),
        (Fraction(11, 4), [Fraction(2), Fraction(3, 4)]),
    ],
)
def test_split_duration(duration: Fraction, parts: list[Fraction]) -> None:
    assert split_duration(duration) == parts
    assert sum(parts) == duration
    for p in parts:
        written_value(p)


@pytest.mark.parametrize("duration", [Fraction(1, 3), Fraction(1, 8), Fraction(0)])
def test_split_duration_impossible(duration: Fraction) -> None:
    with pytest.raises(ValueError):
        split_duration(duration)


def test_core_bbox_is_the_head() -> None:
    core = symbols.core_bbox(symbols.dotted(symbols.EIGHTH_NOTE))
    full = symbols.bbox(symbols.dotted(symbols.EIGHTH_NOTE))
    assert core.top > full.top and core.right < full.right
    assert (core.top + core.bottom) / 2 == pytest.approx(0)
    rest = symbols.QUARTER_REST
    assert symbols.core_bbox(rest) == symbols.bbox(rest)


def _contains(outer: smufl.BBox, inner: smufl.BBox) -> bool:
    return (
        outer.left <= inner.left
        and outer.top <= inner.top
        and inner.right <= outer.right
        and inner.bottom <= outer.bottom
    )


def test_tuplet_number_in_the_box() -> None:
    """The number is in the symbol's box (the layout keeps it clear): left
    of an eighth's stem, inside the box of head and stem; above a whole
    note or a rest, which it makes taller."""
    eighth = symbols.with_tuplet(symbols.EIGHTH_NOTE, 3)
    assert bbox(eighth) == bbox(symbols.EIGHTH_NOTE)
    for number in symbols._tuplet_boxes(eighth):
        assert _contains(bbox(eighth), number)
    whole = symbols.with_tuplet(symbols.WHOLE_NOTE, 3)
    rest = symbols.with_tuplet(symbols.EIGHTH_REST, 3)
    assert bbox(whole).top < bbox(symbols.WHOLE_NOTE).top
    assert bbox(rest).top < bbox(symbols.EIGHTH_REST).top
    assert symbols.core_bbox(rest) == symbols.core_bbox(symbols.EIGHTH_REST)


def test_triplet_written_value() -> None:
    assert written_value(Fraction(1, 3), (3, 2)) == (NoteValue.EIGHTH, 0)
    assert written_value(Fraction(2, 3), (3, 2)) == (NoteValue.QUARTER, 0)
