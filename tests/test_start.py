"""start.py the way a person runs it, on every system."""

import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

START = Path(__file__).parent.parent / "start.py"


def test_one_command_opens_the_app(tmp_path):
    command = [sys.executable, START, "--data", tmp_path, "web", "--port", "0", "--no-browser"]
    with subprocess.Popen(command, stdout=subprocess.PIPE, cwd=tmp_path) as app:
        try:
            address = re.search(rb"http://127\.0\.0\.1:\d+", app.stdout.readline()).group().decode()
            with urllib.request.urlopen(address, timeout=20) as answer:
                assert "Course Grades Tracker" in answer.read().decode()
            with urllib.request.urlopen(f"{address}/js/app.js", timeout=20) as answer:
                assert answer.headers["Content-Type"].startswith("text/javascript")
        finally:
            app.terminate()


def test_hebrew_in_an_old_console(tmp_path):
    """A Windows console may start with an encoding that has no Hebrew letters."""

    def run(*arguments):
        command = [sys.executable, START, "--data", tmp_path, *arguments]
        environment = {**os.environ, "PYTHONIOENCODING": "cp1252"}
        done = subprocess.run(command, capture_output=True, env=environment, check=True)
        return done.stdout.decode("utf-8")

    run("add", "אלגוריתמים", "--points", "5", "--grade", "91")
    assert "אלגוריתמים" in run("list")
