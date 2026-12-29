"""What a grade book is made of."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum

from grades_tracker.core.numbers import ZERO


class Semester(str, Enum):
    """When a course is taken. The order here is the order in the year."""

    A = "A"
    B = "B"
    WHOLE_YEAR = "year"
    SUMMER = "summer"


SEMESTER_ORDER = {semester: position for position, semester in enumerate(Semester)}


class Result(str, Enum):
    """How a course ended."""

    PENDING = "pending"  # not finished yet
    GRADE = "grade"  # a number
    PASS = "pass"  # passed, exempt or recognized, with no number
    FAIL = "fail"  # failed, with no number


@dataclass(frozen=True, order=True)
class Term:
    year: int
    semester_position: int

    @property
    def semester(self) -> Semester:
        return list(Semester)[self.semester_position]


@dataclass(frozen=True)
class Part:
    """One piece of a course grade, like the exam or the exercises."""

    name: str
    weight: Decimal
    grade: Decimal | None = None
    only_if_helps: bool = False  # a protective part ("magen"): ignored when it lowers the grade
    must_pass: bool = False


@dataclass(frozen=True)
class Course:
    name: str
    points: Decimal
    id: int = 0
    code: str = ""
    category_id: int | None = None
    year: int = 1
    semester: Semester = Semester.A
    result: Result = Result.PENDING
    grade: Decimal | None = None
    expected: Decimal | None = None
    extra: bool = False  # taken beyond the degree
    parts: tuple[Part, ...] = ()

    @property
    def term(self) -> Term:
        return Term(self.year, SEMESTER_ORDER[self.semester])

    def is_same_course(self, other: Course) -> bool:
        """Whether two entries are attempts at one course."""
        if self.code and other.code:
            return self.code.casefold() == other.code.casefold()
        return self.name.casefold().split() == other.name.casefold().split()


@dataclass(frozen=True)
class Category:
    """An area of the degree, with the points it needs."""

    name: str
    required_points: Decimal = ZERO
    id: int = 0


@dataclass(frozen=True)
class Degree:
    name: str = ""
    total_points: Decimal | None = None
    target_average: Decimal | None = None
    categories: tuple[Category, ...] = field(default=())
