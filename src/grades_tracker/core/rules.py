"""The rules a university uses to turn grades into an average.

To support another university, add an entry to PRESETS.
To support a new way of treating repeated courses, add one to REPEAT_POLICIES.
Their names on screen are preset_<name> and repeated_<name> in web/static/locales.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from decimal import Decimal

from grades_tracker.core.models import Course, Result
from grades_tracker.core.numbers import HUNDRED

RepeatPolicy = Callable[["Rules", Sequence[Course]], Sequence[Course]]


@dataclass(frozen=True)
class Rules:
    pass_grade: Decimal = Decimal(60)
    repeated: str = "last"  # a key of REPEAT_POLICIES
    failed_counts: bool = True  # whether a failed course lowers the average
    worded_fail_grade: Decimal = Decimal(54)  # what "fail" without a number is worth
    whole_grades: bool = True  # whether a course grade is rounded to a whole number

    def value(self, course: Course) -> Decimal | None:
        """The number a finished course brings to the average, if it has one."""
        if course.result is Result.GRADE:
            return course.grade
        if course.result is Result.FAIL:
            return self.worded_fail_grade
        return None

    def passed(self, course: Course) -> bool:
        if course.result is Result.PASS:
            return True
        return (
            course.result is Result.GRADE
            and course.grade is not None
            and course.grade >= self.pass_grade
        )

    def attempts_that_count(self, attempts: Sequence[Course]) -> Sequence[Course]:
        """Pick from finished attempts at one course, given oldest first."""
        return REPEAT_POLICIES[self.repeated](self, attempts)

    @property
    def retake_replaces(self) -> bool:
        return self.repeated != "all"


def _last(_rules: Rules, attempts: Sequence[Course]) -> Sequence[Course]:
    return attempts[-1:]


def _best(rules: Rules, attempts: Sequence[Course]) -> Sequence[Course]:
    def rank(course: Course) -> tuple[bool, Decimal]:
        value = rules.value(course)
        return rules.passed(course), HUNDRED if value is None else value

    return [max(attempts, key=rank)] if attempts else []


def _all(_rules: Rules, attempts: Sequence[Course]) -> Sequence[Course]:
    return attempts


REPEAT_POLICIES: dict[str, RepeatPolicy] = {"last": _last, "best": _best, "all": _all}

# The Hebrew University of Jerusalem, Teaching and Learning Regulations 2023:
# 60 passes (11.1.1), the last grade counts even if it is lower (9.1.1, 10.3),
# and "fail" without a number is worth 54 in the average (9.1.2.2).
HEBREW_UNIVERSITY = Rules()

PRESETS: dict[str, Rules] = {
    "huji": HEBREW_UNIVERSITY,
}


def preset_of(rules: Rules) -> str:
    """The name of the matching preset, or "custom"."""
    return next((name for name, preset in PRESETS.items() if preset == rules), "custom")
