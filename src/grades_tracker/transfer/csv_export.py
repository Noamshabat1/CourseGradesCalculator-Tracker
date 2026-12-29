"""The course list as a CSV file that opens cleanly in Excel, Hebrew included."""

from __future__ import annotations

import csv
import io
from collections.abc import Iterable

from grades_tracker.core.models import Course, Degree, Result
from grades_tracker.core.numbers import show

HEADERS = ("Course", "Code", "Points", "Category", "Year", "Semester", "Grade", "Extra")
WORDS = {Result.PASS: "Pass", Result.FAIL: "Fail", Result.PENDING: ""}
FORMULA_STARTS = ("=", "+", "-", "@")


def to_csv(degree: Degree, courses: Iterable[Course]) -> str:
    names = {category.id: category.name for category in degree.categories}
    text = io.StringIO()
    writer = csv.writer(text, lineterminator="\r\n")
    writer.writerow(HEADERS)
    for course in courses:
        grade = show(course.grade) if course.grade is not None else WORDS[course.result]
        writer.writerow(
            [
                _plain(course.name),
                _plain(course.code),
                show(course.points),
                _plain(names.get(course.category_id or 0, "")),
                course.year,
                course.semester.value,
                grade,
                "yes" if course.extra else "",
            ]
        )
    return "\ufeff" + text.getvalue()  # the mark tells Excel that the file is UTF-8


def _plain(text: str) -> str:
    """Keep a spreadsheet from running a name as a formula."""
    return f"'{text}" if text.startswith(FORMULA_STARTS) else text
