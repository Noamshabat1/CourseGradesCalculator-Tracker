import json

import pytest

from grades_tracker.cli import main


@pytest.fixture
def grades(tmp_path, capsys):
    def run(*arguments):
        code = main(["--data", str(tmp_path / "data"), *map(str, arguments)])
        output = capsys.readouterr()
        return code, output.out + output.err

    return run


def test_a_whole_session(grades):
    assert grades("add", "Logic", "--points", 4, "--grade", 80, "--category", "CS")[0] == 0
    grades("add", "מתמטיקה", "--points", 6, "--grade", 90, "--year", 2)
    code, text = grades("list", "--sort", "grade")
    assert code == 0
    assert text.index("מתמטיקה") < text.index("Logic")
    assert "Average: 86.00" in grades("summary")[1]
    grades("edit", 1, "--grade", "pass")
    assert "Average: 90.00" in grades("summary")[1]
    assert "Removed Logic." in grades("remove", 1)[1]
    assert "Logic" not in grades("list")[1]


def test_filter_by_category(grades):
    grades("sample")
    text = grades("list", "--category", "economics")[1]
    assert "Game Theory" in text
    assert "Psychology" not in text


def test_goal(grades):
    grades("add", "A", "--points", 40, "--grade", 80)
    text = grades("goal", 85, "--points", 100)[1]
    assert text.strip() == "To finish with 85, average 88.34 in your last 60 points."


def test_mistakes_get_a_plain_message(grades):
    assert grades("add", "A", "--points", 4, "--grade", 900) == (
        1,
        "Grade: use a number from 0 to 100.\n",
    )
    assert grades("remove", 5)[0] == 1
    assert "can't be used" in grades("import", "missing.csv")[1]


def test_files_go_out_and_come_back(grades, tmp_path):
    grades("sample")
    table, backup = tmp_path / "courses.csv", tmp_path / "backup.json"
    grades("export", table)
    grades("export", backup)
    before = grades("list")[1]
    assert len(json.loads(backup.read_text(encoding="utf-8"))["courses"]) == 15
    assert grades("clear")[0] == 1, "clearing needs --yes"
    grades("clear", "--yes")
    assert grades("import", table)[1].startswith("Added 15 courses.")
    assert grades("import", table)[1].startswith("Added 0 courses. 15 were already there.")
    grades("import", backup)
    assert grades("summary")[1].startswith("Average: 85.49")
    assert "Game Theory" in before
