"""A window over the command line (Gooey): `cithare-gui`.

Two commands in the sidebar: "partition" (the `cithare` command, the
PDF opened at the end) and "config" (`cithare config`, prefilled with the
current file). Gooey runs this module again without the window
(`--ignore-gooey`) to do the work, and offers to edit and run again at
the end. The argument groups (`cithare.gui.labels.GROUPS`) are tabs: the
first ones hold what is used most, the others what is needed less
often.
"""

import shlex
import subprocess
import sys

import wx
from gooey import Gooey, GooeyParser

import cithare
from cithare import config, configure
from cithare.gui import labels
from cithare.system import default_output


def get_argument_parser(parser: GooeyParser | None = None) -> GooeyParser:
    """A GooeyParser: not an ArgumentParser, but used as one (it wraps
    one)."""
    if parser is None:
        parser = GooeyParser(prog="cithare-gui", description="Partitions de cithare")
    commands = parser.add_subparsers(dest="command", required=True)

    score = commands.add_parser(
        "partition", prog="Partition", help="Faire une partition"
    )
    cithare.get_argument_parser(score)
    labels.translate(score._actions, labels.SCORE)
    labels.translate_groups(score._action_groups)
    _widgets(score, score="FileChooser", output="FileSaver", config="FileChooser")
    score.set_defaults(open=True)
    # Gooey leaves a positional's default out of its field.
    score.options["output"] = {"initial_value": str(default_output())}

    settings = commands.add_parser(
        "config", prog="Configuration", help="Modifier la configuration"
    )
    configure.get_argument_parser(settings)
    labels.translate(settings._actions, labels.CONFIG)
    labels.translate_groups(settings._action_groups)
    _widgets(settings, config="FileChooser")
    try:
        current = config.values(config.load())
    except (OSError, config.ConfigError):
        current = config.values(config.Config())
    settings.set_defaults(
        **{
            configure.dest(section, key): " ".join(value)
            if isinstance(value := current[section][key], list)
            else value
            for section, key in configure.KEYS
        }
    )
    return parser


def _widgets(parser: object, **widgets: str) -> None:
    """Gooey widgets of some arguments (file choosers): GooeyParser keeps
    them by destination."""
    if isinstance(parser, GooeyParser):
        parser.widgets.update(widgets)


class _LightApp(wx.App):
    """Gooey sets light backgrounds but leaves the text to the system: in
    macOS's dark mode, white on light grey. Light appearance throughout."""

    def OnInit(self) -> bool:  # noqa: N802 (wx's name)
        self.SetAppearance(wx.App.Appearance.Light)
        return True


wx.App = _LightApp  # ty: ignore[invalid-assignment]  # Gooey: wx.App(False)


def _target() -> str:
    """The command Gooey runs to do the work: this module, with the same
    Python (in the Windows archive, pythonw.exe: no console window)."""
    command = [sys.executable, "-u", "-m", "cithare.gui"]
    if sys.platform == "win32":
        return subprocess.list2cmdline(command)
    return shlex.join(command)


@Gooey(
    program_name="Cithare",
    language="french",
    target=_target(),
    # Through cmd.exe, Windows would open a console window at each run.
    requires_shell=sys.platform != "win32",
    default_size=(760, 800),
    navigation="SIDEBAR",
    sidebar_title="Cithare",
    tabbed_groups=True,
    # One field a row: with two, Gooey sizes a row by one field and cuts
    # the longer help of the other.
    required_cols=1,
    optional_cols=1,
    show_success_modal=False,
)
def run() -> None:
    """Entry point of `cithare-gui` (see pyproject.toml)."""
    arguments = get_argument_parser().parse_args()
    if arguments.command == "config":
        configure.call_main(arguments)
    else:
        cithare.call_main(arguments)
