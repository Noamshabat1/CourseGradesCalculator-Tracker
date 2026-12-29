import csv
import io

import pytest

from grades_tracker.core.errors import InvalidInput
from grades_tracker.transfer.table_import import read_table


def courses(text):
    return [row.data for row in read_table(text)]


def fields(row, *names):
    return tuple(row[name] for name in names)


def test_a_table_copied_from_a_spreadsheet():
    rows = courses(
        "Course name\tCredits\tGrade\tType\tYear\tSemester\n"
        "Calculus 1\t7\t82\tMath\t1\tA\n"
        "Writing\t2\tPass\tGeneral\t1\tSpring\n"
        "Algorithms\t5\t\tCS\t2\tSemester B\n"
    )
    assert fields(rows[0], "name", "points", "grade", "category") == (
        "Calculus 1",
        "7",
        "82",
        "Math",
    )
    assert fields(rows[1], "result", "semester") == ("pass", "B")
    assert fields(rows[2], "result", "year", "semester") == ("pending", 2, "B")


def test_a_hebrew_table():
    rows = courses(
        "מס' קורס\tשם הקורס\tנ\"ז\tציון\tשנה\tסמסטר\n"
        "67101\tמבוא למדעי המחשב\t7\t95\tתשפ\"ג\tא'\n"
        "80131\tחשבון אינפיניטסימלי 1\t7\t81\tתשפ\"ד\tב'\n"
        '1234\tאבן פינה\t2\tעבר\tתשפ"ד\tקיץ\n'
    )
    assert fields(rows[0], "code", "name", "points", "grade") == (
        "67101",
        "מבוא למדעי המחשב",
        "7",
        "95",
    )
    assert [fields(row, "year", "semester") for row in rows] == [(1, "A"), (2, "B"), (2, "summer")]
    assert rows[2]["result"] == "pass"


@pytest.mark.parametrize("mark", [",", ";", "|"])
def test_files_with_any_common_separator(mark):
    text = "\ufeffCourse,Points,Grade\nLogic,4,77\n".replace(",", mark)
    assert fields(courses(text)[0], "name", "points", "grade") == ("Logic", "4", "77")


def test_columns_are_recognized_without_headings():
    row = courses("67101\tIntro to CS\t7\t95\n80131\tCalculus\t5\t81\n")[1]
    assert fields(row, "code", "name", "points", "grade") == ("80131", "Calculus", "5", "81")


@pytest.mark.parametrize(
    "years", [("2021/22", "2023/24"), ("2021", "2023"), ("א", "ב"), ("1", "2")]
)
def test_every_way_of_writing_years(years):
    rows = courses("Course\tPoints\tYear\n" + "".join(f"C{y}\t4\t{y}\n" for y in years))
    assert [row["year"] for row in rows] == [1, 2]


def test_year_and_semester_in_one_column():
    rows = courses('קורס\tנ"ז\tסמסטר\nא1\t4\tתשפ"ג סמסטר ב\nא2\t4\tתשפ"ד סמסטר א\n')
    assert [fields(row, "year", "semester") for row in rows] == [(1, "B"), (2, "A")]


def test_a_semester_number_is_not_mistaken_for_a_year():
    assert fields(courses("Course,Points,Semester\nLogic,4,2\n")[0], "year", "semester") == (1, "B")


def test_a_bad_line_is_reported_and_the_rest_are_kept():
    rows = read_table("Course,Points,Grade\nGood,4,80\nBad,4,900\nMissing,,70\n")
    assert [row.problem_code for row in rows] == ["", "out_of_range", "required"]
    assert rows[1].problem_field == "grade"


@pytest.mark.parametrize("text", ["", "   \n\n", "1,2\n3,4\n"])
def test_text_that_is_not_a_table(text):
    with pytest.raises(InvalidInput):
        read_table(text)


def test_exported_courses_come_back_the_same(full_tracker, tracker_two):
    tracker_two.add_courses(courses(full_tracker.to_csv()))
    assert tracker_two.to_csv() == full_tracker.to_csv()
    assert tracker_two.book().totals == full_tracker.book().totals


def test_courses_already_in_the_book_are_pointed_out(tracker):
    tracker.add_course({"name": "Logic", "points": 4, "result": "grade", "grade": 77})
    found = tracker.read_table("Course,Points,Grade\nlogic,4,77\nLogic,4,90\nSets,4,80\n")
    assert [known for _, known in found] == [True, False, False]


def test_a_name_cannot_run_as_a_spreadsheet_formula(tracker, tracker_two):
    tracker.add_course({"name": "=1+1", "points": 4})
    rows = list(csv.reader(io.StringIO(tracker.to_csv())))
    assert rows[1][0] == "'=1+1"
    assert courses(tracker.to_csv())[0]["name"] == "=1+1"


@pytest.fixture
def tracker_two(tmp_path):
    from grades_tracker.tracker import Tracker

    return Tracker(tmp_path / "second")
