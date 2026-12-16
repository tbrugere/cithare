"""User configuration: the instrument model and the page, entered once.

The geometry depends only on the zither model, not on the score, so it lives
in a YAML file, by default `~/.config/cithare/config.yaml` (or under
`$XDG_CONFIG_HOME`). Every key is optional; missing ones take the defaults of
`Instrument` and `Page`. Lengths and angles are written with their unit,
parsed by Pint:

    instrument:
      lowest_note: C4
      string_spacing: 9 mm
      strings: 25                  # melody strings
      frame_height: 477 mm         # feet of the strings to the frame
      slope_start: 0 mm            # lowest string to where the frame slopes
      wall_angle: 57 degree        # of the slope, from the horizontal
      chords: [C, G, D, A, E, F]   # roots of the major chord groups
    page:
      width: 210 mm
      height: 297 mm
      first_string_x: 11.5 mm
"""

import os
import re
from dataclasses import dataclass, field, fields, replace
from pathlib import Path
from typing import Any

import pint
import yaml

from cithare.layout.instrument import Instrument, Page
from cithare.layout.units import ureg
from cithare.music.score import Pitch, PitchClass


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class Config:
    instrument: Instrument = field(default_factory=Instrument)
    page: Page = field(default_factory=Page)


def default_path() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
    return Path(base) / "cithare" / "config.yaml"


_ONE_NUMBER = re.compile(r"\s*[-+]?(\d+(\.\d*)?|\.\d+)\s*[^\d\s.+-][^\d]*")
"""One number, then a unit: Pint would read '420 297 mm' as a product, and
' mm' as 1 mm."""


def _quantity(where: str, raw: object, like: pint.Quantity) -> pint.Quantity:
    if not isinstance(raw, str) or not _ONE_NUMBER.fullmatch(raw):
        raise ConfigError(f"{where}: expected a value with a unit, e.g. '9 mm'")
    try:
        q = ureg.Quantity(raw)
    except (pint.errors.PintError, ValueError) as e:
        raise ConfigError(f"{where}: cannot read {raw!r}: {e}") from e
    if q.unitless or q.dimensionality != like.dimensionality:
        raise ConfigError(f"{where}: {raw!r} is not in a unit like {like.units}")
    return q


def _chords(where: str, raw: object) -> tuple[PitchClass, ...]:
    if not isinstance(raw, list) or not raw:
        raise ConfigError(f"{where}: expected a list of chord roots, e.g. [C, G, D]")
    try:
        return tuple(PitchClass.parse(str(name)) for name in raw)
    except ValueError as e:
        raise ConfigError(f"{where}: {e}") from e


def _count(where: str, raw: object) -> int:
    try:
        count = int(str(raw))
    except ValueError:
        count = 0
    if isinstance(raw, bool) or count < 1:
        raise ConfigError(f"{where}: expected a whole number, e.g. 25")
    return count


def _section[T: (Instrument, Page)](name: str, raw: object, default: T) -> T:
    if raw is None:
        return default
    if not isinstance(raw, dict):
        raise ConfigError(f"{name}: expected a mapping")
    known = {f.name for f in fields(default)}
    changes: dict[str, Any] = {}
    for key, value in raw.items():
        where = f"{name}.{key}"
        if key == "lowest_string_length":
            raise ConfigError(
                f"{where}: replaced by frame_height (the longest strings) and "
                "slope_start (from the lowest string to where the frame slopes; "
                "0 mm for the same geometry)"
            )
        if key not in known:
            raise ConfigError(
                f"{where}: unknown key (known: {', '.join(sorted(known))})"
            )
        current = getattr(default, key)
        if key == "chords":
            changes[key] = _chords(where, value)
        elif isinstance(current, int):
            changes[key] = _count(where, value)
        elif isinstance(current, Pitch):
            try:
                changes[key] = Pitch.parse(str(value))
            except ValueError as e:
                raise ConfigError(f"{where}: {e}") from e
        else:
            changes[key] = _quantity(where, value, current)
    return replace(default, **changes)


def parse(text: str) -> Config:
    raw = yaml.safe_load(text)
    if raw is None:
        return Config()
    if not isinstance(raw, dict):
        raise ConfigError("expected a mapping at the top level")
    unknown = set(raw) - {"instrument", "page"}
    if unknown:
        raise ConfigError(f"unknown sections: {', '.join(sorted(map(str, unknown)))}")
    return Config(
        instrument=_section("instrument", raw.get("instrument"), Instrument()),
        page=_section("page", raw.get("page"), Page()),
    )


def with_values(conf: Config, section: str, raw: dict[str, object]) -> Config:
    """`conf` with some keys of `section` ("instrument" or "page") changed,
    written as in the file ("9 mm", "C4", [C, G])."""
    if section not in ("instrument", "page"):
        raise ConfigError(f"unknown section: {section}")
    current = getattr(conf, section)
    return replace(conf, **{section: _section(section, raw, current)})


def values(conf: Config) -> dict[str, dict[str, object]]:
    """Every key of `conf`, written as in the file."""
    return {
        name: {f.name: _written(getattr(part, f.name)) for f in fields(part)}
        for name, part in (("instrument", conf.instrument), ("page", conf.page))
    }


def _written(value: object) -> object:
    if isinstance(value, Pitch):
        return value.name_with_octave
    if isinstance(value, int):
        return value
    if isinstance(value, tuple):
        return [_written(v) for v in value]
    if isinstance(value, PitchClass):
        return value.name
    if isinstance(value, pint.Quantity):
        unit = "degree" if value.units == ureg.degree else f"{value.units:~}"
        return f"{value.magnitude:g} {unit}"
    raise TypeError(f"cannot write {value!r}")


def dump(conf: Config) -> str:
    """`conf` as the file holds it: `parse(dump(conf)) == conf`."""
    lines = []
    for section, keys in values(conf).items():
        lines.append(f"{section}:")
        for key, value in keys.items():
            text = (
                f"[{', '.join(map(str, value))}]" if isinstance(value, list) else value
            )
            lines.append(f"  {key}: {text}")
    return "\n".join(lines) + "\n"


def save(conf: Config, path: Path | None = None) -> Path:
    """Write `conf` to `path` (the default file if None); returns the path."""
    path = path or default_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(dump(conf))
    return path


def load(path: Path | None = None) -> Config:
    """Read `path`, or the default file if it exists, or use the defaults."""
    if path is None:
        path = default_path()
        if not path.exists():
            return Config()
    try:
        return parse(path.read_text())
    except ConfigError as e:
        raise ConfigError(f"{path}: {e}") from e
