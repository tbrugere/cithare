"""Build the Windows archive, from any system: dist/Cithare-windows-x64.zip.

Nothing is compiled, everything is downloaded already built:

- Python for Windows: python-build-standalone, the builds uv uses;
- the Windows wheels of the dependencies: uv installs them for another
  platform than its own (the few pure Python ones only published as
  sources are built here, which gives the same result);
- Cithare itself, as a wheel built from this checkout.

Then two launchers, distlib's (those pip uses on Windows): Cithare.exe
opens the window, with pythonw.exe (no console); cithare.exe is the
command line. They find Python relative to themselves (<launcher_dir>),
so the folder can go anywhere.

What Cithare does not need is left out: music21's corpus of scores (only
its code is kept) and matplotlib, which music21 only uses for plots.

    uv run python scripts/build_windows.py [--output dist]

The archive must still be tried on Windows: nothing here runs it.
"""

import argparse
import io
import shutil
import subprocess
import tarfile
import urllib.request
import zipfile
from pathlib import Path

import distlib

ROOT = Path(__file__).resolve().parent.parent
PYTHON_VERSION = "3.14"
PYTHON_URL = (
    "https://github.com/astral-sh/python-build-standalone/releases/download/"
    "20260414/cpython-3.14.4%2B20260414-x86_64-pc-windows-msvc-"
    "install_only_stripped.tar.gz"
)
"""Same minor version as PYTHON_VERSION: the wheels are chosen for it."""
PLATFORM = "x86_64-pc-windows-msvc"
NAME = "Cithare"

UNNEEDED = (
    "matplotlib",
    "mpl_toolkits",
    "pylab.py",
    "contourpy",
    "kiwisolver",
    "cycler",
    "bin",  # scripts for the building system, not Windows
)
"""In site-packages, with their metadata (dist-info)."""

LAUNCHERS = {
    # name: (distlib launcher, Python, code run)
    "Cithare.exe": ("w64.exe", "pythonw.exe", "from cithare.gui import run\nrun()\n"),
    "cithare-cli.exe": ("t64.exe", "python.exe", "from cithare import run\nrun()\n"),
}

README = """\
Cithare : partitions pour cithare à accords
===========================================

Lancer Cithare.exe : une fenêtre s'ouvre, avec deux parties.

- Partition : choisir le fichier à lire (MusicXML ou ABC), puis Démarrer.
  Le PDF s'ouvre une fois écrit.
- Configuration : la géométrie de la cithare et de la page, enregistrée
  pour les prochaines fois.

Le dossier peut être déplacé n'importe où, mais il doit rester entier :
Cithare.exe utilise le dossier python à côté de lui.

En ligne de commande : cithare-cli.exe --help

Licence : CeCILL-B (LICENSE, LICENSE.en). Python et les bibliothèques
incluses gardent leurs licences (dans le dossier python).
"""


def get_argument_parser(
    parser: argparse.ArgumentParser | None = None,
) -> argparse.ArgumentParser:
    if parser is None:
        parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "dist",
        help="folder for the archive and the download cache (default: dist)",
    )
    return parser


def main(output: Path) -> None:
    stage = output / NAME
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True)

    print("Python for Windows")
    with tarfile.open(fileobj=io.BytesIO(_download(output / "cache"))) as tar:
        tar.extractall(stage, filter="data")  # a single "python" folder
    site = stage / "python" / "Lib" / "site-packages"

    print("Cithare and its dependencies, for Windows")
    subprocess.run(
        [
            "uv",
            "pip",
            "install",
            "--quiet",
            "--python-platform",
            PLATFORM,
            "--python-version",
            PYTHON_VERSION,
            "--target",
            str(site),
            f"{ROOT}[gui]",
        ],
        check=True,
    )
    _trim(site)
    built_here = [
        p.relative_to(site) for p in site.rglob("*") if p.suffix in (".so", ".dylib")
    ]
    if built_here:
        raise SystemExit(f"binaries for this system, not Windows: {built_here}")

    print("Launchers")
    for name, (launcher, python, code) in LAUNCHERS.items():
        _launcher(stage / name, launcher, python, code)
    for license_file in ("LICENSE", "LICENSE.en"):
        shutil.copy(ROOT / license_file, stage)
    (stage / "LISEZMOI.txt").write_text(README.replace("\n", "\r\n"), "utf-8")

    archive = shutil.make_archive(
        str(output / f"{NAME}-windows-x64"), "zip", output, NAME
    )
    size = Path(archive).stat().st_size / 1e6
    print(f"wrote {archive} ({size:.0f} MB)")


def _download(cache: Path) -> bytes:
    cache.mkdir(parents=True, exist_ok=True)
    path = cache / PYTHON_URL.rsplit("/", 1)[1].replace("%2B", "+")
    if not path.exists():
        request = urllib.request.Request(
            PYTHON_URL, headers={"User-Agent": "cithare-build"}
        )
        with urllib.request.urlopen(request) as response:
            path.write_bytes(response.read())
    return path.read_bytes()


def _trim(site: Path) -> None:
    """Leave out what Cithare does not need (UNNEEDED, music21's corpus
    of scores)."""
    for name in UNNEEDED:
        for path in [site / name, *site.glob(f"{name}-*.dist-info")]:
            if path.is_dir():
                shutil.rmtree(path)
            elif path.exists():
                path.unlink()
    corpus = site / "music21" / "corpus"
    for path in corpus.iterdir():
        if path.is_dir():  # scores only: the corpus' code is in its .py files
            shutil.rmtree(path)


def _launcher(path: Path, launcher: str, python: str, code: str) -> None:
    """distlib's launcher, then the Python to run (relative to the
    launcher's folder), then the code, zipped: as pip's script .exe."""
    script = io.BytesIO()
    with zipfile.ZipFile(script, "w") as z:
        z.writestr("__main__.py", code)
    shebang = f"#!<launcher_dir>\\python\\{python}\r\n".encode()
    stub = (Path(distlib.__file__).parent / launcher).read_bytes()
    path.write_bytes(stub + shebang + script.getvalue())


if __name__ == "__main__":
    arguments = get_argument_parser().parse_args()
    main(arguments.output)
