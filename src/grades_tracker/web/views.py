"""What the browser gets to see. Numbers go out as text, so none of them lose precision."""

from __future__ import annotations

from collections.abc import Iterable
from decimal import Decimal
from typing import Any

from grades_tracker import __version__
from grades_tracker.core.gradebook import Gradebook, Standing, Totals
from grades_tracker.core.models import Degree, Part, Result
from grades_tracker.core.numbers import show
from grades_tracker.core.parts import Forecast, forecast
from grades_tracker.core.planning import Goal, Retake, expected_grade, goal, projected
from grades_tracker.core.rules import PRESETS, REPEAT_POLICIES, Rules, preset_of
from grades_tracker.tracker import Tracker

TARGETS = (Decimal(70), Decimal(80), Decimal(90), Decimal(95))


def state(tracker: Tracker) -> dict[str, Any]:
    """Everything the screens need, worked out from the saved grade book."""
    book, degree = tracker.book(), tracker.degree()
    future = projected(book)
    return {
        "version": __version__,
        "sample": tracker.is_sample(),
        "data_folder": str(tracker.folder),
        "preferences": tracker.preferences(),
        "rules": {**rules_view(book.rules), "preset": preset_of(book.rules)},
        "presets": {name: rules_view(rules) for name, rules in PRESETS.items()},
        "repeat_policies": list(REPEAT_POLICIES),
        "degree": degree_view(degree, book),
        "courses": [course_view(standing, book) for standing in book.standings],
        "totals": totals_view(book.totals),
        "terms": [
            {
                "year": row.term.year,
                "semester": row.term.semester.value,
                "finished": row.finished,
                **totals_view(row.in_term),
                "overall": _fixed(row.until_now.average),
            }
            for row in book.by_term()
        ],
        "goal": goal_view(goal(book, degree)),
        "projection": {
            **totals_view(future.totals),
            "guesses": sum(expected_grade(course, book) is not None for course in book.courses),
        },
    }


def course_view(standing: Standing, book: Gradebook) -> dict[str, Any]:
    course = standing.course
    return {
        "id": course.id,
        "name": course.name,
        "code": course.code,
        "points": show(course.points),
        "category_id": course.category_id,
        "year": course.year,
        "semester": course.semester.value,
        "result": course.result.value,
        "grade": _number(course.grade),
        "expected": _number(course.expected),
        "extra": course.extra,
        "parts": [part_view(part) for part in course.parts],
        "status": standing.status.value,
        "forecast": parts_forecast(course.parts, book.rules)
        if course.parts and course.result is Result.PENDING
        else None,
    }


def part_view(part: Part) -> dict[str, Any]:
    return {
        "name": part.name,
        "weight": show(part.weight),
        "grade": _number(part.grade),
        "only_if_helps": part.only_if_helps,
        "must_pass": part.must_pass,
    }


def parts_forecast(parts: Iterable[Part], rules: Rules) -> dict[str, Any]:
    targets = [rules.pass_grade, *(target for target in TARGETS if target > rules.pass_grade)]
    return forecast_view(forecast(tuple(parts), rules, targets))


def forecast_view(result: Forecast) -> dict[str, Any]:
    return {
        "so_far": _number(result.so_far),
        "final": _number(result.final),
        "missing": list(result.missing),
        "needed": [{"target": show(target), "grade": grade} for target, grade in result.needed],
    }


def degree_view(degree: Degree, book: Gradebook) -> dict[str, Any]:
    totals = book.by_category()
    return {
        "name": degree.name,
        "total_points": _number(degree.total_points),
        "target_average": _number(degree.target_average),
        "categories": [
            {
                "id": category.id,
                "name": category.name,
                "required_points": show(category.required_points),
                **totals_view(totals.get(category.id, Totals())),
            }
            for category in degree.categories
        ],
    }


def rules_view(rules: Rules) -> dict[str, Any]:
    return {
        "pass_grade": show(rules.pass_grade),
        "repeated": rules.repeated,
        "failed_counts": rules.failed_counts,
        "worded_fail_grade": show(rules.worded_fail_grade),
        "whole_grades": rules.whole_grades,
    }


def goal_view(plan: Goal | None) -> dict[str, Any] | None:
    if plan is None:
        return None
    return {
        "status": plan.status.value,
        "target": show(plan.target),
        "points_left": show(plan.points_left),
        "needed": _fixed(plan.needed),
        "lowest": _fixed(plan.lowest),
        "highest": _fixed(plan.highest),
    }


def retake_view(retake: Retake) -> dict[str, Any]:
    return {
        "id": retake.course.id,
        "average": _fixed(retake.average),
        "change": _fixed(retake.change),
    }


def totals_view(totals: Totals) -> dict[str, Any]:
    return {
        "average": _fixed(totals.average),
        "earned": show(totals.earned),
        "courses": totals.courses,
    }


def _number(number: Decimal | None) -> str | None:
    return None if number is None else show(number)


def _fixed(number: Decimal | None) -> str | None:
    """Averages always show two decimals, so that columns of them line up."""
    return None if number is None else f"{number:.2f}"
