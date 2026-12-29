"""Looking ahead: reaching a target, trying other grades, and what a retake is worth."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from decimal import Decimal
from enum import Enum

from grades_tracker.core.gradebook import Gradebook, Status
from grades_tracker.core.models import Course, Degree, Result
from grades_tracker.core.numbers import HUNDRED, ZERO, round_half_up, round_up
from grades_tracker.core.parts import final_grade


class GoalStatus(str, Enum):
    ON_TRACK = "on_track"  # passing what's left is enough
    NEEDS = "needs"  # a certain average is needed on what's left
    OUT_OF_REACH = "out_of_reach"
    DONE = "done"  # no points left to take


@dataclass(frozen=True)
class Goal:
    status: GoalStatus
    target: Decimal
    points_left: Decimal
    needed: Decimal | None  # average needed on the points that are left
    lowest: Decimal | None  # where you finish if you only just pass everything left
    highest: Decimal | None  # where you finish with 100 in everything left


@dataclass(frozen=True)
class Retake:
    course: Course
    average: Decimal
    change: Decimal


def goal(book: Gradebook, degree: Degree) -> Goal | None:
    """What it takes to finish at the target average. None until both targets are set.

    A failed course has to be taken again, so where a retake replaces the old grade
    it is left out here and its points are among those still to take.
    """
    if degree.target_average is None or not degree.total_points:
        return None
    settled = [
        s
        for s in book.standings
        if s.value is not None and not (s.status is Status.FAILED and book.rules.retake_replaces)
    ]
    points = sum((s.course.points for s in settled), ZERO)
    weighted = sum((s.course.points * (s.value or ZERO) for s in settled), ZERO)
    left = max(degree.total_points - book.totals.earned, ZERO)

    def finish(grade: Decimal) -> Decimal | None:
        return (weighted + left * grade) / (points + left) if points + left else None

    lowest, highest = finish(book.rules.pass_grade), finish(HUNDRED)
    target = degree.target_average
    needed = (target * (points + left) - weighted) / left if left else None
    if needed is None:
        status = GoalStatus.DONE
    elif needed > HUNDRED:
        status = GoalStatus.OUT_OF_REACH
    elif needed <= book.rules.pass_grade:
        status = GoalStatus.ON_TRACK
    else:
        status = GoalStatus.NEEDS
    return Goal(
        status=status,
        target=target,
        points_left=left,
        needed=round_up(needed, 2) if status is GoalStatus.NEEDS and needed is not None else None,
        lowest=None if lowest is None else round_half_up(lowest, 2),
        highest=None if highest is None else round_half_up(highest, 2),
    )


def expected_grade(course: Course, book: Gradebook) -> Decimal | None:
    """What an unfinished course is likely to bring: your guess, or its finished parts."""
    if course.result is not Result.PENDING:
        return None
    return course.expected if course.expected is not None else final_grade(course.parts, book.rules)


def with_grades(book: Gradebook, grades: Mapping[int, Decimal]) -> Gradebook:
    """The same grade book, as if these courses had these grades."""
    return Gradebook(
        (
            replace(course, result=Result.GRADE, grade=grades[course.id])
            if course.id in grades
            else course
            for course in book.courses
        ),
        book.rules,
    )


def projected(book: Gradebook) -> Gradebook:
    """The grade book once every course with an expected grade ends as expected."""
    guesses = {course.id: expected_grade(course, book) for course in book.courses}
    return with_grades(book, {key: grade for key, grade in guesses.items() if grade is not None})


def retakes(book: Gradebook, grade: Decimal) -> list[Retake]:
    """Where this grade in a retake would raise the average, best first."""
    before = book.totals.average
    if before is None:
        return []
    options = []
    for standing in book.standings:
        if standing.value is None or standing.value >= grade:
            continue
        again = replace(standing.course, id=0, result=Result.GRADE, grade=grade, year=99)
        after = Gradebook([*book.courses, again], book.rules).totals.average
        if after is not None and after > before:
            options.append(Retake(standing.course, after, after - before))
    return sorted(options, key=lambda option: option.change, reverse=True)
