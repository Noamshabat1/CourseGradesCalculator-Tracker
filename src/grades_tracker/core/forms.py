"""Turns plain input (from a form, a file or a command) into checked objects."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from decimal import Decimal
from enum import Enum
from typing import Any, TypeVar

from grades_tracker.core.errors import InvalidInput
from grades_tracker.core.models import Category, Course, Degree, Part, Result, Semester
from grades_tracker.core.numbers import HUNDRED, ZERO, parse_number, parse_optional
from grades_tracker.core.rules import REPEAT_POLICIES, Rules

Input = Mapping[str, Any]
Choice = TypeVar("Choice", bound=Enum)

NAME_LENGTH = 200
CODE_LENGTH = 40
MAX_PARTS = 20
MAX_CATEGORIES = 40
MAX_COURSE_POINTS = Decimal(60)
MAX_DEGREE_POINTS = Decimal(1000)
MAX_YEAR = 10


def course_from(data: Input) -> Course:
    result = _choice(data.get("result") or Result.PENDING, "result", Result)
    grade = parse_optional(data.get("grade"), "grade", ZERO, HUNDRED)
    if result is Result.GRADE and grade is None:
        raise InvalidInput("required", "grade")
    category_id = data.get("category_id")
    return Course(
        name=_text(data.get("name"), "name", NAME_LENGTH, required=True),
        points=parse_number(_given(data, "points"), "points", ZERO, MAX_COURSE_POINTS),
        code=_text(data.get("code"), "code", CODE_LENGTH),
        category_id=None if category_id in (None, "") else _whole(category_id, "category", 1, None),
        year=_whole(data.get("year") or 1, "year", 1, MAX_YEAR),
        semester=_choice(data.get("semester") or Semester.A, "semester", Semester),
        result=result,
        grade=grade if result is Result.GRADE else None,
        expected=parse_optional(data.get("expected"), "expected", ZERO, HUNDRED)
        if result is Result.PENDING
        else None,
        extra=bool(data.get("extra")),
        parts=parts_from(data.get("parts") or ()),
    )


def parts_from(items: Sequence[Input]) -> tuple[Part, ...]:
    if len(items) > MAX_PARTS:
        raise InvalidInput("too_many", "parts", max=MAX_PARTS)
    parts = tuple(
        Part(
            name=_text(item.get("name"), "part_name", NAME_LENGTH, required=True),
            weight=parse_number(
                _given(item, "weight", "part_weight"), "part_weight", ZERO, HUNDRED
            ),
            grade=parse_optional(item.get("grade"), "part_grade", ZERO, HUNDRED),
            only_if_helps=bool(item.get("only_if_helps")),
            must_pass=bool(item.get("must_pass")),
        )
        for item in items
    )
    if parts and not any(part.weight > 0 and not part.only_if_helps for part in parts):
        raise InvalidInput("no_weight", "part_weight")
    return parts


def degree_from(data: Input) -> Degree:
    items = data.get("categories") or ()
    if len(items) > MAX_CATEGORIES:
        raise InvalidInput("too_many", "categories", max=MAX_CATEGORIES)
    categories = tuple(
        Category(
            id=_whole(item.get("id") or 0, "category", 0, None),
            name=_text(item.get("name"), "category_name", NAME_LENGTH, required=True),
            required_points=parse_optional(
                item.get("required_points"), "required_points", ZERO, MAX_DEGREE_POINTS
            )
            or ZERO,
        )
        for item in items
    )
    seen: set[str] = set()
    for category in categories:
        if category.name.casefold() in seen:
            raise InvalidInput("duplicate_name", "category_name", value=category.name)
        seen.add(category.name.casefold())
    return Degree(
        name=_text(data.get("name"), "degree_name", NAME_LENGTH),
        total_points=parse_optional(
            data.get("total_points"), "total_points", ZERO, MAX_DEGREE_POINTS
        ),
        target_average=parse_optional(data.get("target_average"), "target_average", ZERO, HUNDRED),
        categories=categories,
    )


def rules_from(data: Input) -> Rules:
    repeated = str(data.get("repeated"))
    if repeated not in REPEAT_POLICIES:
        raise InvalidInput("unknown_choice", "repeated", value=repeated)
    return Rules(
        pass_grade=parse_number(_given(data, "pass_grade"), "pass_grade", ZERO, HUNDRED),
        repeated=repeated,
        failed_counts=bool(data.get("failed_counts")),
        worded_fail_grade=parse_number(
            _given(data, "worded_fail_grade"), "worded_fail_grade", ZERO, HUNDRED
        ),
        whole_grades=bool(data.get("whole_grades")),
    )


def _given(data: Input, key: str, field: str = "") -> object:
    value = data.get(key)
    if value is None or str(value).strip() == "":
        raise InvalidInput("required", field or key)
    return value


def _text(value: object, field: str, longest: int, required: bool = False) -> str:
    text = " ".join(str(value or "").split())
    if required and not text:
        raise InvalidInput("required", field)
    if len(text) > longest:
        raise InvalidInput("too_long", field, max=longest)
    return text


def _whole(value: object, field: str, minimum: int, maximum: int | None) -> int:
    try:
        number = int(str(value).strip())
    except ValueError:
        raise InvalidInput("not_a_number", field, value=str(value)[:40]) from None
    if number < minimum or (maximum is not None and number > maximum):
        raise InvalidInput("out_of_range", field, min=minimum, max=maximum or "any")
    return number


def _choice(value: object, field: str, choices: type[Choice]) -> Choice:
    try:
        return choices(value)
    except ValueError:
        raise InvalidInput("unknown_choice", field, value=str(value)[:40]) from None
