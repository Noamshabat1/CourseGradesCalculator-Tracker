"""A whole grade book: what each course adds, and the averages that come out."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from functools import cached_property

from grades_tracker.core.models import Course, Result, Term
from grades_tracker.core.numbers import ZERO, round_half_up
from grades_tracker.core.rules import Rules


class Status(str, Enum):
    """Why a course is in the average, or why it isn't."""

    COUNTED = "counted"
    FAILED = "failed"
    PASSED = "passed"  # points, no number
    PENDING = "pending"
    REPLACED = "replaced"  # another attempt at the same course counts instead
    EXTRA = "extra"


@dataclass(frozen=True)
class Standing:
    """What one course does for the average and for the degree."""

    course: Course
    status: Status
    value: Decimal | None = None  # what it brings to the average
    earned: Decimal = ZERO  # points it adds to the degree


@dataclass(frozen=True)
class Totals:
    """A weighted average, kept as a sum so that it can be extended exactly."""

    points: Decimal = ZERO  # points behind the average
    weighted: Decimal = ZERO
    earned: Decimal = ZERO  # points towards the degree
    courses: int = 0

    @property
    def average(self) -> Decimal | None:
        return round_half_up(self.weighted / self.points, 2) if self.points else None


@dataclass(frozen=True)
class TermTotals:
    term: Term
    finished: bool  # whether any course in it has ended
    in_term: Totals
    until_now: Totals


class Gradebook:
    def __init__(self, courses: Iterable[Course], rules: Rules) -> None:
        self.rules = rules
        self.courses = sorted(courses, key=lambda course: (course.term, course.id))

    @cached_property
    def standings(self) -> list[Standing]:
        """One standing for each course, in the order they were taken."""
        by_id: dict[int, Standing] = {}
        for attempts in self._attempts_by_course():
            counting = {id(course) for course in self.rules.attempts_that_count(attempts)}
            points_given = False
            for course in reversed(attempts):
                if id(course) not in counting:
                    by_id[id(course)] = Standing(course, Status.REPLACED)
                    continue
                standing = self._standing(course, give_points=not points_given)
                points_given = points_given or standing.earned > 0
                by_id[id(course)] = standing
        return [
            by_id.get(id(course))
            or Standing(course, Status.EXTRA if course.extra else Status.PENDING)
            for course in self.courses
        ]

    @cached_property
    def totals(self) -> Totals:
        return add_up(self.standings)

    def by_term(self) -> list[TermTotals]:
        """Each semester's own average as it counts today, and the overall one by its end."""
        rows = []
        for term in sorted({course.term for course in self.courses}):
            until_now = Gradebook((c for c in self.courses if c.term <= term), self.rules)
            rows.append(
                TermTotals(
                    term=term,
                    finished=any(
                        c.term == term and c.result is not Result.PENDING for c in self.courses
                    ),
                    in_term=add_up(s for s in self.standings if s.course.term == term),
                    until_now=until_now.totals,
                )
            )
        return rows

    def by_category(self) -> dict[int | None, Totals]:
        groups: dict[int | None, list[Standing]] = {}
        for standing in self.standings:
            groups.setdefault(standing.course.category_id, []).append(standing)
        return {category: add_up(standings) for category, standings in groups.items()}

    def _attempts_by_course(self) -> list[list[Course]]:
        groups: list[list[Course]] = []
        for course in self.courses:
            if course.extra or course.result is Result.PENDING:
                continue
            group = next((g for g in groups if g[0].is_same_course(course)), None)
            if group is None:
                groups.append([course])
            else:
                group.append(course)
        return groups

    def _standing(self, course: Course, give_points: bool) -> Standing:
        passed = self.rules.passed(course)
        value = self.rules.value(course)
        earned = course.points if passed and give_points else ZERO
        if not passed:
            return Standing(
                course, Status.FAILED, value if self.rules.failed_counts else None, earned
            )
        return Standing(course, Status.PASSED if value is None else Status.COUNTED, value, earned)


def add_up(standings: Iterable[Standing]) -> Totals:
    items: Sequence[Standing] = list(standings)
    valued = [(s.course.points, s.value) for s in items if s.value is not None]
    return Totals(
        points=sum((points for points, _ in valued), ZERO),
        weighted=sum((points * value for points, value in valued), ZERO),
        earned=sum((s.earned for s in items), ZERO),
        courses=sum(1 for s in items if s.status in (Status.COUNTED, Status.FAILED, Status.PASSED)),
    )
