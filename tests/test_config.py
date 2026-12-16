from pathlib import Path

import pytest

from cithare import config
from cithare.config import Config, ConfigError, dump, load, parse, with_values
from cithare.configure import run
from cithare.layout.instrument import Instrument, Page
from cithare.layout.units import Q_, mm, to_mm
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
        "instrument:\n  string_count: 21\n",  # unknown key
        "page:\n  width: 420 297 mm\n",
        "page:\n  width: ' mm'\n",
        "instrument:\n  strings: 0\n",
        "instrument:\n  strings: 9 mm\n",
        "instrument:\n  lowest_string_length: 477 mm\n",  # replaced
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


def test_angle_needs_a_unit() -> None:
    with pytest.raises(ConfigError, match="with a unit"):
        parse("instrument:\n  wall_angle: '5'\n")


def test_dump_round_trip() -> None:
    conf = with_values(
        Config(), "instrument", {"string_spacing": "9.2 mm", "chords": ["C", "G"]}
    )
    assert parse(dump(conf)) == conf
    assert "string_spacing: 9.2 mm" in dump(conf)
    assert "chords: [C, G]" in dump(conf)


def test_config_subcommand(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "c.yaml"
    run(["--config", str(path), "--string-spacing", "9.2 mm", "--chords", "C, G D"])
    conf = load(path)
    assert conf.instrument.string_spacing == Q_(9.2, mm)
    assert [c.name for c in conf.instrument.chords] == ["C", "G", "D"]
    with pytest.raises(SystemExit):
        run(["--config", str(path), "--wall-angle", "5"])
    assert load(path) == conf


def test_strings_round_trip() -> None:
    conf = parse("instrument:\n  strings: 21\n")
    assert conf.instrument.strings == 21
    assert parse(dump(conf)) == conf
