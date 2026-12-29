"""Reads courses from a table copied out of a spreadsheet or a website, or from a CSV file.

Columns are found by their headings, in English or Hebrew. Without headings they are
found by what is in them. To teach it a new heading, add it to HEADINGS.
"""

from __future__ import annotations

import csv
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

from grades_tracker.core.errors import InvalidInput
from grades_tracker.core.forms import course_from
from grades_tracker.core.models import Result, Semester

MAX_ROWS = 500

HEADINGS = {
    "name": ("course", "course name", "name", "title", "subject",
             "קורס", "שם הקורס", "שם קורס", "שם", "מקצוע"),
    "code": ("code", "course code", "number", "course number", "id",
             "קוד", "קוד קורס", "מספר", "מספר קורס", "מס קורס", "מספר הקורס"),
    "points": ("points", "credits", "credit", "credit points", "units", "ects", "nz",
               "נז", "נקודות", "נקודות זכות", "נק זכות", "נקז"),
    "grade": ("grade", "final grade", "score", "mark", "result",
              "ציון", "ציון סופי", "תוצאה"),
    "category": ("category", "type", "area", "group", "סוג", "קטגוריה", "תחום", "חטיבה", "אשכול"),
    "year": ("year", "academic year", "שנה", "שנת לימודים", "שנהל"),
    "semester": ("semester", "term", "סמסטר", "סמ"),
    "extra": ("extra",),
}  # fmt: skip

SEMESTERS = {
    Semester.A: ("a", "1", "fall", "autumn", "winter", "א"),
    Semester.B: ("b", "2", "spring", "ב"),
    Semester.SUMMER: ("summer", "c", "3", "קיץ", "ק", "ג"),
    Semester.WHOLE_YEAR: ("year", "whole year", "yearly", "annual", "שנתי"),
}
PASS_WORDS = ("pass", "passed", "p", "exempt", "exemption", "exmp", "credit", "tc", "comp",
              "עבר", "עברה", "פטור", "השלים", "השלימה", "זיכוי")  # fmt: skip
FAIL_WORDS = ("fail", "failed", "f", "נכשל", "נכשלה")
NO_GRADE = ("", "-", "--", "n/a", "none", "טרם", "אין")
HEBREW_YEARS = ("א", "ב", "ג", "ד", "ה", "ו", "ז")
LETTER_VALUES = {
    letter: value
    for letters, values in (
        ("אבגדהוזחט", range(1, 10)),
        ("יכלמנסעפצ", range(10, 100, 10)),
        ("קרשת", range(100, 500, 100)),
    )
    for letter, value in zip(letters, values, strict=True)
}


@dataclass(frozen=True)
class ImportedRow:
    """One line of the table, ready to be shown before anything is added."""

    data: dict[str, Any]
    problem: str = ""  # why it can't be added, as a message
    problem_code: str = ""
    problem_field: str = ""
    problem_details: dict[str, str] = field(default_factory=dict)


def read_table(text: str) -> list[ImportedRow]:
    rows = [[_clean(cell) for cell in row] for row in _split(text)]
    rows = [row for row in rows if any(row)]
    if not rows:
        raise InvalidInput("nothing_to_import")
    columns, body = _find_columns(rows)
    if "name" not in columns:
        raise InvalidInput("unreadable_table")
    if len(body) > MAX_ROWS:
        raise InvalidInput("too_many", "rows", max=MAX_ROWS)

    def cell(row: Sequence[str], column: str) -> str:
        position = columns.get(column)
        return row[position] if position is not None and position < len(row) else ""

    def year(row: Sequence[str]) -> str:
        """Some tables write the year beside the semester, in one column."""
        beside = cell(row, "semester")
        return cell(row, "year") or (beside if _calendar_year(beside) else "")

    years = _year_reader([year(row) for row in body])
    return [
        _read_row({**{column: cell(row, column) for column in HEADINGS}, "year": year(row)}, years)
        for row in body
        if cell(row, "name")
    ]


def _read_row(cells: dict[str, str], years: Callable[[str], int]) -> ImportedRow:
    result, grade = _grade(cells["grade"])
    semester = cells["semester"] or (cells["year"] if _calendar_year(cells["year"]) else "")
    data: dict[str, Any] = {
        "name": cells["name"],
        "code": cells["code"],
        "points": cells["points"],
        "category": cells["category"],
        "year": years(cells["year"]),
        "semester": _semester(semester).value,
        "result": result.value,
        "grade": grade,
        "extra": cells["extra"].casefold() in ("yes", "true", "1"),
    }
    try:
        course_from(data)
    except InvalidInput as problem:
        return ImportedRow(data, str(problem), problem.code, problem.field, problem.details)
    return ImportedRow(data)


def _split(text: str) -> list[list[str]]:
    lines = text.lstrip("\ufeff").splitlines(keepends=True)
    delimiter = max("\t;|,", key=lambda mark: sum(line.count(mark) for line in lines[:20]))
    if any("\t" in line for line in lines):
        delimiter = "\t"
    return list(csv.reader(lines, delimiter=delimiter))


def _clean(cell: str) -> str:
    text = re.sub(r"[\s\u200e\u200f\u202a-\u202e]+", " ", cell).strip()
    return text[1:] if text.startswith("'") else text


def _find_columns(rows: list[list[str]]) -> tuple[dict[str, int], list[list[str]]]:
    """The place of each column, and the rows under the headings."""
    for number, row in enumerate(rows[:10]):
        found: dict[str, int] = {}
        for position, text in enumerate(row):
            column = _heading(text)
            if column and column not in found:
                found[column] = position
        if "name" in found and len(found) >= 2:
            return found, rows[number + 1 :]
    return _guess_columns(rows), rows


def _heading(text: str) -> str | None:
    plain = re.sub(r"[^\w\s]", "", text).casefold().strip()
    return next((column for column, names in HEADINGS.items() if plain in names), None)


def _guess_columns(rows: list[list[str]]) -> dict[str, int]:
    """Tell columns apart by their content when there are no headings."""
    width = max(len(row) for row in rows)
    found: dict[str, int] = {}
    longest_text = 0
    for position in range(width):
        cells = [row[position] for row in rows if position < len(row) and row[position]]
        numbers = [float(c.replace(",", ".")) for c in cells if re.fullmatch(r"\d+([.,]\d+)?", c)]
        if cells and len(numbers) >= len(cells) * 0.6:
            top = max(numbers)
            column = "points" if top <= 20 else "grade" if top <= 100 else "code"
            found.setdefault(column, position)
        elif sum(map(len, cells)) > longest_text:
            longest_text = sum(map(len, cells))
            found["name"] = position
    return found


def _grade(text: str) -> tuple[Result, str]:
    plain = text.casefold().strip(" .*")
    if plain in NO_GRADE:
        return Result.PENDING, ""
    if plain in PASS_WORDS:
        return Result.PASS, ""
    if plain in FAIL_WORDS:
        return Result.FAIL, ""
    return Result.GRADE, text.strip(" *")


def _semester(text: str) -> Semester:
    plain = re.sub(r"[^\w\s]", "", text).casefold()
    words = [plain.strip(), *plain.split()]
    for word in words:
        for semester, names in SEMESTERS.items():
            if word in names:
                return semester
    return Semester.A


def _year_reader(cells: list[str]) -> Callable[[str], int]:
    """Years come as 1, 2, 3 or as calendar years. Calendar years become 1, 2, 3 in order."""
    calendar = sorted({year for year in map(_calendar_year, cells) if year})

    def read(text: str) -> int:
        year = _calendar_year(text)
        if year:
            return calendar.index(year) + 1
        plain = re.sub(r"[^\w]", "", text)
        if plain in HEBREW_YEARS:
            return HEBREW_YEARS.index(plain) + 1
        digits = re.search(r"\d+", text)
        return min(max(int(digits.group()), 1), 10) if digits else 1

    return read


def _calendar_year(text: str) -> int | None:
    """2023, 2022/23 or תשפ"ג as one number that can be sorted."""
    western = re.search(r"\b(19|20)\d\d\b", text)
    if western:
        return int(western.group())
    for word in text.split():
        letters = re.sub(r"[^א-ת]", "", word)
        if letters.startswith("תש"):
            return sum(LETTER_VALUES.get(letter, 0) for letter in letters)
    return None
