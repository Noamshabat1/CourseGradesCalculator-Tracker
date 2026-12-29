"""The addresses the browser calls. A new one is a function with a @route above it."""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from grades_tracker.core.errors import InvalidInput
from grades_tracker.core.forms import parts_from
from grades_tracker.core.numbers import HUNDRED, ZERO, parse_number
from grades_tracker.core.planning import retakes, with_grades
from grades_tracker.tracker import Tracker
from grades_tracker.web import views


@dataclass(frozen=True)
class File:
    """An answer the browser saves instead of reading."""

    name: str
    content_type: str
    text: str


@dataclass(frozen=True)
class Request:
    body: Any = None
    number: int = 0  # the {number} in the address

    def field(self, name: str) -> Any:
        return self.body.get(name) if isinstance(self.body, Mapping) else None

    @property
    def form(self) -> Mapping[str, Any]:
        if not isinstance(self.body, Mapping):
            raise InvalidInput("required", "form")
        return self.body


Handler = Callable[[Tracker, Request], Any]
ROUTES: list[tuple[str, re.Pattern[str], Handler]] = []


def route(method: str, path: str) -> Callable[[Handler], Handler]:
    pattern = re.compile(re.escape(path).replace(r"\{number\}", r"(?P<number>\d{1,9})"))

    def register(handler: Handler) -> Handler:
        ROUTES.append((method, pattern, handler))
        return handler

    return register


def find(method: str, path: str) -> tuple[Handler, int] | None:
    for known_method, pattern, handler in ROUTES:
        match = pattern.fullmatch(path)
        if match and method == known_method:
            return handler, int(match.groupdict().get("number") or 0)
    return None


@route("GET", "/api/state")
def get_state(tracker: Tracker, _request: Request) -> Any:
    return views.state(tracker)


# Everything that changes the grade book answers with its new state.


@route("POST", "/api/courses")
def add_courses(tracker: Tracker, request: Request) -> Any:
    items = request.field("courses")
    if not isinstance(items, list) or not all(isinstance(item, Mapping) for item in items):
        raise InvalidInput("nothing_to_import")
    added = tracker.add_courses(items)
    return {**views.state(tracker), "added": added}


@route("PUT", "/api/courses/{number}")
def update_course(tracker: Tracker, request: Request) -> Any:
    tracker.update_course(request.number, request.form)
    return views.state(tracker)


@route("DELETE", "/api/courses/{number}")
def remove_course(tracker: Tracker, request: Request) -> Any:
    tracker.remove_course(request.number)
    return views.state(tracker)


@route("PUT", "/api/degree")
def save_degree(tracker: Tracker, request: Request) -> Any:
    tracker.save_degree(request.form)
    return views.state(tracker)


@route("PUT", "/api/rules")
def save_rules(tracker: Tracker, request: Request) -> Any:
    tracker.save_rules(request.form)
    return views.state(tracker)


@route("PUT", "/api/preferences")
def save_preferences(tracker: Tracker, request: Request) -> Any:
    tracker.save_preferences(request.form)
    return views.state(tracker)


@route("POST", "/api/sample")
def load_sample(tracker: Tracker, _request: Request) -> Any:
    tracker.load_sample()
    return views.state(tracker)


@route("POST", "/api/clear")
def clear(tracker: Tracker, _request: Request) -> Any:
    tracker.clear()
    return views.state(tracker)


@route("POST", "/api/restore")
def restore(tracker: Tracker, request: Request) -> Any:
    tracker.restore(request.body)
    return views.state(tracker)


# Questions that change nothing.


@route("POST", "/api/forecast")
def forecast(tracker: Tracker, request: Request) -> Any:
    parts = parts_from(request.field("parts") or ())
    return views.parts_forecast(parts, tracker.store.rules())


@route("POST", "/api/what-if")
def what_if(tracker: Tracker, request: Request) -> Any:
    grades = {
        int(number): _grade(grade) for number, grade in dict(request.field("grades") or {}).items()
    }
    return views.totals_view(with_grades(tracker.book(), grades).totals)


@route("POST", "/api/retakes")
def best_retakes(tracker: Tracker, request: Request) -> Any:
    options = retakes(tracker.book(), _grade(request.field("grade")))
    return [views.retake_view(option) for option in options]


@route("POST", "/api/read-table")
def read_table(tracker: Tracker, request: Request) -> Any:
    return [
        {
            **row.data,
            "known": known,
            "problem": {
                "code": row.problem_code,
                "field": row.problem_field,
                "details": row.problem_details,
            }
            if row.problem
            else None,
        }
        for row, known in tracker.read_table(str(request.field("text") or ""))
    ]


@route("GET", "/api/courses.csv")
def courses_file(tracker: Tracker, _request: Request) -> File:
    return File("courses.csv", "text/csv", tracker.to_csv())


@route("GET", "/api/backup.json")
def backup_file(tracker: Tracker, _request: Request) -> File:
    text = json.dumps(tracker.to_backup(), ensure_ascii=False, indent=2)
    return File("grades-backup.json", "application/json", text)


def _grade(value: object) -> Decimal:
    return parse_number(value if value is not None else "", "grade", ZERO, HUNDRED)
