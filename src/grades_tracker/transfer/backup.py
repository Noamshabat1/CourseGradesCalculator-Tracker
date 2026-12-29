"""A full backup in one readable JSON file."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import replace
from typing import Any

from grades_tracker.core.errors import InvalidInput
from grades_tracker.core.forms import course_from, degree_from, rules_from
from grades_tracker.core.models import Course, Degree
from grades_tracker.core.numbers import show
from grades_tracker.core.rules import Rules

APP = "course-grades-tracker"
VERSION = 1


def dump(degree: Degree, rules: Rules, courses: Iterable[Course]) -> dict[str, Any]:
    names = {category.id: category.name for category in degree.categories}
    return {
        "app": APP,
        "version": VERSION,
        "degree": {
            "name": degree.name,
            "total_points": _show(degree.total_points),
            "target_average": _show(degree.target_average),
            "categories": [
                {"name": c.name, "required_points": show(c.required_points)}
                for c in degree.categories
            ],
        },
        "rules": {
            "pass_grade": show(rules.pass_grade),
            "repeated": rules.repeated,
            "failed_counts": rules.failed_counts,
            "worded_fail_grade": show(rules.worded_fail_grade),
            "whole_grades": rules.whole_grades,
        },
        "courses": [
            {
                "name": course.name,
                "code": course.code,
                "points": show(course.points),
                "category": names.get(course.category_id or 0, ""),
                "year": course.year,
                "semester": course.semester.value,
                "result": course.result.value,
                "grade": _show(course.grade),
                "expected": _show(course.expected),
                "extra": course.extra,
                "parts": [
                    {
                        "name": part.name,
                        "weight": show(part.weight),
                        "grade": _show(part.grade),
                        "only_if_helps": part.only_if_helps,
                        "must_pass": part.must_pass,
                    }
                    for part in course.parts
                ],
            }
            for course in courses
        ],
    }


def load(data: Any) -> tuple[Degree, Rules, list[Course]]:
    """Check a backup and read it. Nothing is accepted unless all of it is valid."""
    if not isinstance(data, Mapping) or data.get("app") != APP:
        raise InvalidInput("not_a_backup")
    if data.get("version") != VERSION:
        raise InvalidInput("newer_backup")
    try:
        degree = degree_from(data["degree"])
        degree = replace(
            degree,
            categories=tuple(
                replace(category, id=number) for number, category in enumerate(degree.categories, 1)
            ),
        )
        ids = {category.name.casefold(): category.id for category in degree.categories}
        courses = [
            course_from(
                {**item, "category_id": ids.get(str(item.get("category") or "").strip().casefold())}
            )
            for item in data["courses"]
        ]
        return degree, rules_from(data["rules"]), courses
    except (KeyError, TypeError, AttributeError):
        raise InvalidInput("not_a_backup") from None


def _show(number: Any) -> str | None:
    return None if number is None else show(number)
