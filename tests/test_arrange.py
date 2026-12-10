from fractions import Fraction

from cithare.arrange import RIGHT_MARGIN, _leftmost
from cithare.config import Config
from cithare.layout.instrument import Sheet
from cithare.music.score import Event, Note, Pitch, Score


def score(*midis: int) -> Score:
    melody: list[Event] = [Note(Fraction(1), Pitch(m)) for m in midis]
    return Score("s", melody)


def test_highest_note_on_the_rightmost_string() -> None:
    conf = Config()
    lowest = conf.instrument.lowest_note
    strings = Sheet(conf.instrument, conf.page, leftmost=lowest).string_count()
    high = lowest.midi + strings + 5
    assert _leftmost(score(high - 3, high), conf) == Pitch(
        high - (strings - 1 - RIGHT_MARGIN)
    )


def test_not_below_the_instrument() -> None:
    conf = Config()
    lowest = conf.instrument.lowest_note
    assert _leftmost(score(lowest.midi + 2, lowest.midi + 4), conf) == lowest
