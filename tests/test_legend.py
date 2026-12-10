from pathlib import Path

from cithare.arrange import arrange
from cithare.config import Config
from cithare.input.reader import read_score
from cithare.layout.compact import Style
from cithare.layout.legend import legend_entries, legend_texts
from cithare.layout.marks import layout_obstacles
from cithare.layout.placed import LegendEntry
from cithare.layout.units import to_mm
from cithare.music.score import Chord, ChordKind, PitchClass
from cithare.music.transpose import playability

DATA = Path(__file__).parent / "data"
GROUPS = tuple(PitchClass.parse(n) for n in ("C", "G", "D", "A", "E", "F"))


def chord(name: str) -> Chord:
    minor = name.endswith("m")
    root = PitchClass.parse(name.removesuffix("m"))
    return Chord(root, ChordKind.MINOR if minor else ChordKind.MAJOR)


def test_entries_in_group_order_with_notes() -> None:
    changes = [chord(n) for n in ("Bb", "Am", "G", "A", "Am", "C")]
    entries = legend_entries(changes, GROUPS, playability(changes, GROUPS))
    assert entries == (
        LegendEntry("C"),
        LegendEntry("G"),
        LegendEntry("Am", retune=("C#", "C")),
        LegendEntry("A", "cordes mélodiques"),
        LegendEntry("Bb", "absent de la cithare"),
    )


def test_row_is_lower_than_column() -> None:
    entries = [LegendEntry("C"), LegendEntry("Am", retune=("C#", "C"))]
    column, texts, arrows = legend_texts(entries, full=True)
    row, _, _ = legend_texts(entries, full=False)
    assert [t[0] for t in texts] == ["C", "Am", "C#", "C"]
    assert len(arrows) == 1
    assert row.bottom < column.bottom


def test_placed_clear_of_everything() -> None:
    conf = Config()
    done = arrange(read_score(DATA / "tune.abc"), conf)
    legend = done.layout.legend
    assert legend is not None and legend.full
    box, _, _ = legend_texts(legend.entries, legend.full)
    box = box.shifted(to_mm(legend.x), to_mm(legend.y))
    assert layout_obstacles(done.layout, to_mm(Style().header)).clear(box)
