"""Opens Course Grades Tracker: python start.py

Needs Python 3.10 or newer and nothing else. Commands work here too: python start.py list
"""

import sys
from pathlib import Path

if sys.version_info < (3, 10):  # noqa: UP036
    sys.exit("Course Grades Tracker needs Python 3.10 or newer: https://www.python.org/downloads/")

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from grades_tracker.cli import main

if __name__ == "__main__":
    sys.exit(main())
