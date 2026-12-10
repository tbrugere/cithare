"""What depends on the operating system."""

import os
import subprocess
import sys
from pathlib import Path


def open_file(path: Path) -> None:
    """Open `path` with the system's default application."""
    if sys.platform == "darwin":
        subprocess.run(["open", str(path)], check=False)
    elif sys.platform == "win32":
        os.startfile(path)
    else:
        subprocess.run(["xdg-open", str(path)], check=False)
