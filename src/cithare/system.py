"""What depends on the operating system."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path


def open_file(path: Path) -> None:
    """Open `path` with the system's default application."""
    if sys.platform == "darwin":
        subprocess.run(["open", str(path)], check=False)
    elif sys.platform == "win32":
        os.startfile(path)
    else:
        subprocess.run(["xdg-open", str(path)], check=False)


def default_output() -> Path:
    """Where the PDF goes unless told: /tmp/partition.pdf (the system's
    temporary folder on Windows)."""
    folder = Path(tempfile.gettempdir()) if sys.platform == "win32" else Path("/tmp")
    return folder / "partition.pdf"
