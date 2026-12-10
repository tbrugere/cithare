from pathlib import Path

import pytest

from cithare import config
from cithare.config import Config, ConfigError
from cithare.layout.instrument import Instrument, Page
from cithare.layout.units import to_mm
from cithare.music.score import Pitch


def test_empty_is_defaults() -> None:
    assert config.parse("") == Config()
    assert config.parse("instrument:\n") == Config()


def test_full_example_from_docstring() -> None:
    doc = config.__doc__ or ""
    example = doc[doc.index("    instrument:") :]
    assert config.parse(example) == Config()


def test_partial_and_units_converted() -> None:
    c = config.parse("instrument:\n  lowest_note: G3\n  string_spacing: 0.35 inch\n")
    assert c.instrument.lowest_note == Pitch.parse("G3")
    assert to_mm(c.instrument.string_spacing) == pytest.approx(8.89)
    assert c.instrument.wall_angle == Instrument().wall_angle
    assert c.page == Page()


@pytest.mark.parametrize(
    "text",
    [
        "instrument:\n  string_spacing: 9\n",  # no unit
        "instrument:\n  string_spacing: 9 degree\n",  # wrong dimension
        "instrument:\n  wall_angle: 57 mm\n",
        "instrument:\n  lowest_note: H4\n",
        "instrument:\n  strings: 21\n",  # unknown key
        "pages:\n  width: 210 mm\n",  # unknown section
        "- a list\n",
    ],
)
def test_errors(text: str) -> None:
    with pytest.raises(ConfigError):
        config.parse(text)


def test_load_missing_default_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert config.default_path() == tmp_path / "cithare" / "config.yaml"
    assert config.load() == Config()


def test_load_file_error_names_the_file(tmp_path: Path) -> None:
    f = tmp_path / "c.yaml"
    f.write_text("instrument:\n  string_spacing: 9\n")
    with pytest.raises(ConfigError, match=r"c\.yaml"):
        config.load(f)


def test_chords() -> None:
    conf = config.parse("instrument:\n  chords: [C, G, Bb]\n")
    assert [c.name for c in conf.instrument.chords] == ["C", "G", "Bb"]
    with pytest.raises(config.ConfigError, match="chord roots"):
        config.parse("instrument:\n  chords: C\n")
    with pytest.raises(config.ConfigError, match="not a note name"):
        config.parse("instrument:\n  chords: [H]\n")
