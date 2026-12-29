"""Working out one course grade from its parts, and what is still needed."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from decimal import Decimal

from grades_tracker.core.models import Part
from grades_tracker.core.numbers import HUNDRED, ZERO, round_half_up
from grades_tracker.core.rules import Rules


@dataclass(frozen=True)
class Forecast:
    """Where a course stands, and what the missing parts must bring."""

    so_far: Decimal | None  # average of the parts that already have a grade
    final: Decimal | None  # the course grade, once every part that always counts is graded
    missing: tuple[str, ...]  # parts that always count and have no grade yet
    needed: tuple[tuple[Decimal, int | None], ...]  # (target, grade needed on what's missing)


def final_grade(parts: Sequence[Part], rules: Rules) -> Decimal | None:
    """The course grade, or None while a part that always counts has no grade."""
    if any(part.grade is None for part in _always_counting(parts)):
        return None
    average = _average(parts)
    if average is None:
        return None
    grade = round_half_up(average) if rules.whole_grades else round_half_up(average, 2)
    failed = [
        part.grade
        for part in parts
        if part.must_pass and part.grade is not None and part.grade < rules.pass_grade
    ]
    return min([grade, *failed])


def forecast(parts: Sequence[Part], rules: Rules, targets: Sequence[Decimal] = ()) -> Forecast:
    missing = tuple(part.name for part in _always_counting(parts) if part.grade is None)
    so_far = _average([part for part in parts if part.grade is not None])
    return Forecast(
        so_far=None if so_far is None else round_half_up(so_far, 2),
        final=final_grade(parts, rules),
        missing=missing,
        needed=tuple((target, needed_grade(parts, rules, target)) for target in targets)
        if missing
        else (),
    )


def needed_grade(parts: Sequence[Part], rules: Rules, target: Decimal) -> int | None:
    """The lowest whole grade which, on every missing part, reaches the target.

    None means that even 100 isn't enough.
    """
    low, high = 0, 101
    while low < high:
        middle = (low + high) // 2
        final = final_grade(_filled(parts, Decimal(middle)), rules) if middle <= 100 else HUNDRED
        if final is not None and final >= target:
            high = middle
        else:
            low = middle + 1
    return low if low <= 100 else None


def _always_counting(parts: Sequence[Part]) -> list[Part]:
    return [part for part in parts if not part.only_if_helps]


def _filled(parts: Sequence[Part], grade: Decimal) -> list[Part]:
    return [
        replace(part, grade=grade) if part.grade is None and not part.only_if_helps else part
        for part in parts
    ]


def _average(parts: Sequence[Part]) -> Decimal | None:
    """Weighted average. A protective part joins only while it raises the result."""
    graded = [
        (part.weight, part.grade) for part in _always_counting(parts) if part.grade is not None
    ]
    weight = sum((w for w, _ in graded), ZERO)
    total = sum((w * g for w, g in graded), ZERO)
    protective = sorted(
        (
            (part.weight, part.grade)
            for part in parts
            if part.only_if_helps and part.grade is not None
        ),
        key=lambda pair: pair[1],
        reverse=True,
    )
    for part_weight, grade in protective:
        if weight and grade * weight > total:
            weight += part_weight
            total += part_weight * grade
    return total / weight if weight else None
