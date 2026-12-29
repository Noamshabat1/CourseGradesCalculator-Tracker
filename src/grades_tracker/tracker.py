"""Everything the app can do, in one place. The browser and the command line both use it."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Any

from grades_tracker.core.errors import InvalidInput
from grades_tracker.core.forms import course_from, degree_from, rules_from
from grades_tracker.core.gradebook import Gradebook
from grades_tracker.core.models import Category, Course, Degree
from grades_tracker.sample import sample_grades
from grades_tracker.storage.store import Store
from grades_tracker.transfer import backup
from grades_tracker.transfer.csv_export import to_csv
from grades_tracker.transfer.table_import import ImportedRow, read_table

LANGUAGES = {"en": "ltr", "he": "rtl"}  # and the side each one is read from
PREFERENCES = {"language": tuple(LANGUAGES), "theme": ("system", "light", "dark")}


class Tracker:
    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.store = Store(folder / "grades.db")

    # Reading

    def book(self) -> Gradebook:
        return Gradebook(self.store.courses(), self.store.rules())

    def degree(self) -> Degree:
        return self.store.degree()

    def is_sample(self) -> bool:
        return bool(self.store.setting("sample"))

    def preferences(self) -> dict[str, str]:
        saved = self.store.setting("preferences") or {}
        return {key: saved.get(key, choices[0]) for key, choices in PREFERENCES.items()}

    # Changing

    def add_course(self, data: Mapping[str, Any]) -> int:
        return self.add_courses([data])[0]

    def add_courses(self, items: Sequence[Mapping[str, Any]]) -> list[int]:
        """Add all of them, or none if one isn't valid."""
        if not items:
            raise InvalidInput("nothing_to_import")
        for item in items:
            course_from(item)
        return self.store.add_courses([self._course(item) for item in items])

    def update_course(self, course_id: int, data: Mapping[str, Any]) -> None:
        course_from(data)
        self.store.update_course(course_id, self._course(data))

    def remove_course(self, course_id: int) -> None:
        self.store.delete_course(course_id)

    def save_degree(self, data: Mapping[str, Any]) -> None:
        degree = degree_from(data)
        known = {category.id for category in self.degree().categories}
        self.store.save_degree(
            replace(
                degree,
                categories=tuple(
                    category if category.id in known else replace(category, id=0)
                    for category in degree.categories
                ),
            )
        )

    def save_rules(self, data: Mapping[str, Any]) -> None:
        self.store.save_rules(rules_from(data))

    def save_preferences(self, data: Mapping[str, Any]) -> None:
        chosen = self.preferences()
        for key, choices in PREFERENCES.items():
            if key in data:
                if data[key] not in choices:
                    raise InvalidInput("unknown_choice", key, value=data[key])
                chosen[key] = data[key]
        self.store.save_setting("preferences", chosen)

    # In and out

    def read_table(self, text: str) -> list[tuple[ImportedRow, bool]]:
        """The courses in a table, each with whether it's already in the grade book."""
        existing = self.store.courses()

        def is_known(row: ImportedRow) -> bool:
            if row.problem:
                return False
            course = course_from(row.data)
            return any(
                course.is_same_course(other)
                and (course.term, course.result, course.grade)
                == (other.term, other.result, other.grade)
                for other in existing
            )

        return [(row, is_known(row)) for row in read_table(text)]

    def to_csv(self) -> str:
        return to_csv(self.degree(), self.book().courses)

    def to_backup(self) -> dict[str, Any]:
        return backup.dump(self.degree(), self.store.rules(), self.book().courses)

    def restore(self, data: Any) -> None:
        degree, rules, courses = backup.load(data)
        self._keep_a_copy()
        self.store.replace_all(degree, rules, courses)
        self.store.save_setting("sample", False)

    def load_sample(self) -> None:
        if self.store.courses():
            raise InvalidInput("not_empty")
        degree, courses = sample_grades(self.preferences()["language"])
        self.store.replace_all(degree, self.store.rules(), courses)
        self.store.save_setting("sample", True)

    def clear(self) -> None:
        self._keep_a_copy()
        self.store.replace_all(Degree(), self.store.rules(), [])
        self.store.save_setting("sample", False)

    # Helpers

    def _course(self, data: Mapping[str, Any]) -> Course:
        """Accept a category by its number or by its name, and add a name that is new."""
        course = course_from(data)
        categories = self.degree().categories
        if course.category_id is not None:
            if course.category_id not in {category.id for category in categories}:
                raise InvalidInput("not_found", "category")
            return course
        name = " ".join(str(data.get("category") or "").split())
        if not name:
            return course
        return replace(course, category_id=self._category_id(name))

    def _category_id(self, name: str) -> int:
        degree = self.degree()
        if name.casefold() not in {category.name.casefold() for category in degree.categories}:
            self.save_degree(
                {
                    "name": degree.name,
                    "total_points": degree.total_points,
                    "target_average": degree.target_average,
                    "categories": [
                        *(vars(category) for category in degree.categories),
                        vars(Category(name)),
                    ],
                }
            )
        return next(c.id for c in self.degree().categories if c.name.casefold() == name.casefold())

    def _keep_a_copy(self) -> None:
        """Before everything is replaced, save a backup file that Restore can read."""
        if self.is_sample() or not self.store.courses():
            return
        folder = self.folder / "backups"
        folder.mkdir(exist_ok=True)
        name = datetime.now().strftime("grades-%Y-%m-%d-%H%M%S.json")
        text = json.dumps(self.to_backup(), ensure_ascii=False, indent=2)
        (folder / name).write_text(text, encoding="utf-8")
