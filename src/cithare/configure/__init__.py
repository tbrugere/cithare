"""Editing the configuration file: `cithare config` (see
`cithare.config` for the file).

Every key of the file has an option; only the options given change, the
rest of the file stays. Without any, prints the file.
"""

import re
import sys
from argparse import ArgumentParser, Namespace
from dataclasses import fields
from pathlib import Path

from cithare import config
from cithare.layout.instrument import Instrument, Page

KEYS: tuple[tuple[str, str], ...] = (
    *(("instrument", f.name) for f in fields(Instrument)),
    *(("page", f.name) for f in fields(Page)),
)
"""(section, key) of every key of the file."""

_DEFAULTS = config.values(config.Config())


def _example(section: str, key: str) -> str:
    """The default value, as given on the command line."""
    value = _DEFAULTS[section][key]
    return " ".join(map(str, value)) if isinstance(value, list) else str(value)


def option(section: str, key: str) -> str:
    """`--string-spacing`, `--page-width`."""
    prefix = "" if section == "instrument" else f"{section}-"
    return f"--{prefix}{key.replace('_', '-')}"


def dest(section: str, key: str) -> str:
    return f"{section}__{key}"


def get_argument_parser(parser: ArgumentParser | None = None) -> ArgumentParser:
    if parser is None:
        parser = ArgumentParser(
            prog="cithare config",
            description="Edit the configuration: instrument and page.",
        )
    groups = {name: parser.add_argument_group(name) for name, _ in KEYS}
    groups["advanced"] = parser.add_argument_group("advanced")
    groups["advanced"].add_argument(
        "--config",
        type=Path,
        default=None,
        metavar="FILE",
        help=f"file to edit (default: {config.default_path()})",
    )
    for section, key in KEYS:
        groups[section].add_argument(
            option(section, key),
            dest=dest(section, key),
            default=None,
            metavar="VALUE",
            help=f"{section}.{key}, e.g. {_example(section, key)!r}",
        )
    return parser


def main(path: Path | None, changes: dict[str, dict[str, object]]) -> None:
    """Write the keys of `changes` (by section, written as in the file) into
    the file at `path` (the default one if None), then print it."""
    try:
        conf = config.load(path) if path is None or path.exists() else config.Config()
        for section, raw in changes.items():
            if raw:
                conf = config.with_values(conf, section, raw)
    except (OSError, config.ConfigError) as e:
        sys.exit(f"cithare config: {e}")
    if any(changes.values()):
        path = config.save(conf, path)
        print(f"wrote {path}:")
    print(config.dump(conf), end="")


def changes_from(arguments: Namespace) -> dict[str, dict[str, object]]:
    """The options given, by section; chords as a list."""
    changes: dict[str, dict[str, object]] = {}
    for section, key in KEYS:
        value = getattr(arguments, dest(section, key))
        if value is None or value == "":
            continue
        if key == "chords":
            value = [n for n in re.split(r"[\s,]+", str(value)) if n]
        changes.setdefault(section, {})[key] = value
    return changes


def call_main(arguments: Namespace) -> None:
    main(arguments.config, changes_from(arguments))


def run(argv: list[str] | None = None) -> None:
    call_main(get_argument_parser().parse_args(argv))
