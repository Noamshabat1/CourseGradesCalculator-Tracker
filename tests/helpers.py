"""Short ways to write courses in tests."""

from dataclasses import replace
from decimal import Decimal

from grades_tracker.core.gradebook import Gradebook
from grades_tracker.core.models import Course, Result
from grades_tracker.core.rules import HEBREW_UNIVERSITY

D = Decimal


def course(name="Course", points="4", grade=None, **more):
    result = Result.PENDING if grade is None else Result.GRADE
    return Course(
        name=name,
        points=D(points),
        grade=None if grade is None else D(grade),
        **{"result": result, **more},
    )


def book(*courses, rules=HEBREW_UNIVERSITY):
    return Gradebook([c if c.id else _with_id(c, i) for i, c in enumerate(courses, 1)], rules)


def _with_id(item, number):
    return replace(item, id=number)
