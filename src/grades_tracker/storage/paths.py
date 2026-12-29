"""Where the grade book lives: the user's own folder, away from the code."""

from __future__ import annotations

import os
import sys
from pathlib import Path

FOLDER = "CourseGradesTracker"


def data_folder() -> Path:
    """The usual place for an app's data on this system. GRADES_DATA overrides it."""
    chosen = os.environ.get("GRADES_DATA")
    if chosen:
        return Path(chosen).expanduser()
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming") / FOLDER
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / FOLDER
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / FOLDER
