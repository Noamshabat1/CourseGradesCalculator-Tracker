"""The grade book in a SQLite file."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict
from decimal import Decimal
from pathlib import Path
from typing import Any

from grades_tracker.core.errors import NotFound
from grades_tracker.core.forms import rules_from
from grades_tracker.core.models import Category, Course, Degree, Part, Result, Semester
from grades_tracker.core.rules import HEBREW_UNIVERSITY, Rules

# Each entry moves the file one version up. Never change one that was released: add another.
MIGRATIONS = (
    """
    CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
    CREATE TABLE categories (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        required_points TEXT NOT NULL,
        position INTEGER NOT NULL
    );
    CREATE TABLE courses (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        code TEXT NOT NULL,
        points TEXT NOT NULL,
        category_id INTEGER REFERENCES categories (id) ON DELETE SET NULL,
        year INTEGER NOT NULL,
        semester TEXT NOT NULL,
        result TEXT NOT NULL,
        grade TEXT,
        expected TEXT,
        extra INTEGER NOT NULL
    );
    CREATE TABLE parts (
        course_id INTEGER NOT NULL REFERENCES courses (id) ON DELETE CASCADE,
        position INTEGER NOT NULL,
        name TEXT NOT NULL,
        weight TEXT NOT NULL,
        grade TEXT,
        only_if_helps INTEGER NOT NULL,
        must_pass INTEGER NOT NULL,
        PRIMARY KEY (course_id, position)
    );
    """,
)

COURSE_COLUMNS = (
    "name", "code", "points", "category_id", "year",
    "semester", "result", "grade", "expected", "extra",
)  # fmt: skip


class Store:
    def __init__(self, path: Path) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._open() as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            for number, script in enumerate(MIGRATIONS[version:], version + 1):
                db.executescript(f"BEGIN; {script} PRAGMA user_version = {number}; COMMIT;")

    # Courses

    def courses(self) -> list[Course]:
        with self._open() as db:
            parts: dict[int, list[Part]] = {}
            for row in db.execute("SELECT * FROM parts ORDER BY course_id, position"):
                parts.setdefault(row["course_id"], []).append(_part(row))
            rows = db.execute("SELECT * FROM courses ORDER BY id")
            return [_course(row, tuple(parts.get(row["id"], ()))) for row in rows]

    def course(self, course_id: int) -> Course:
        found = next((course for course in self.courses() if course.id == course_id), None)
        if found is None:
            raise NotFound("course")
        return found

    def add_courses(self, courses: list[Course]) -> list[int]:
        with self._open() as db:
            return [_insert_course(db, course) for course in courses]

    def update_course(self, course_id: int, course: Course) -> None:
        assignments = ", ".join(f"{column} = ?" for column in COURSE_COLUMNS)
        with self._open() as db:
            changed = db.execute(
                f"UPDATE courses SET {assignments} WHERE id = ?",
                [*_course_values(course), course_id],
            )
            if changed.rowcount == 0:
                raise NotFound("course")
            _replace_parts(db, course_id, course.parts)

    def delete_course(self, course_id: int) -> None:
        with self._open() as db:
            if db.execute("DELETE FROM courses WHERE id = ?", [course_id]).rowcount == 0:
                raise NotFound("course")

    # The degree, the rules and the settings

    def degree(self) -> Degree:
        saved = self.setting("degree") or {}
        with self._open() as db:
            rows = db.execute("SELECT * FROM categories ORDER BY position, id").fetchall()
        return Degree(
            name=saved.get("name", ""),
            total_points=_decimal(saved.get("total_points")),
            target_average=_decimal(saved.get("target_average")),
            categories=tuple(
                Category(row["name"], Decimal(row["required_points"]), row["id"]) for row in rows
            ),
        )

    def save_degree(self, degree: Degree) -> None:
        """Categories are matched by id. One that is gone leaves its courses without a category."""
        with self._open() as db:
            _save_degree(db, degree)

    def rules(self) -> Rules:
        saved = self.setting("rules")
        return rules_from(saved) if saved else HEBREW_UNIVERSITY

    def save_rules(self, rules: Rules) -> None:
        self.save_setting("rules", asdict(rules))

    def setting(self, key: str) -> Any:
        with self._open() as db:
            row = db.execute("SELECT value FROM settings WHERE key = ?", [key]).fetchone()
        return json.loads(row["value"]) if row else None

    def save_setting(self, key: str, value: Any) -> None:
        with self._open() as db:
            _save_setting(db, key, value)

    # Everything at once

    def replace_all(self, degree: Degree, rules: Rules, courses: list[Course]) -> None:
        """Swap the whole grade book in one step: either all of it changes or none of it."""
        with self._open() as db:
            db.execute("DELETE FROM courses")
            db.execute("DELETE FROM categories")
            _save_degree(db, degree)
            _save_setting(db, "rules", asdict(rules))
            for course in courses:
                _insert_course(db, course)

    @contextmanager
    def _open(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.path)
        try:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys = ON")
            with db:
                yield db
        finally:
            db.close()


def _save_setting(db: sqlite3.Connection, key: str, value: Any) -> None:
    db.execute(
        "INSERT INTO settings VALUES (?, ?) ON CONFLICT (key) DO UPDATE SET value = excluded.value",
        [key, json.dumps(value, default=str, ensure_ascii=False)],
    )


def _save_degree(db: sqlite3.Connection, degree: Degree) -> None:
    details = {
        "name": degree.name,
        "total_points": degree.total_points,
        "target_average": degree.target_average,
    }
    _save_setting(db, "degree", details)
    kept = []
    for position, category in enumerate(degree.categories):
        cursor = db.execute(
            "INSERT INTO categories VALUES (?, ?, ?, ?) ON CONFLICT (id) DO UPDATE SET"
            " name = excluded.name, required_points = excluded.required_points,"
            " position = excluded.position RETURNING id",
            [category.id or None, category.name, str(category.required_points), position],
        )
        kept.append(cursor.fetchone()[0])
    marks = ", ".join("?" for _ in kept)
    db.execute(f"DELETE FROM categories WHERE id NOT IN ({marks})", kept)


def _insert_course(db: sqlite3.Connection, course: Course) -> int:
    marks = ", ".join("?" for _ in COURSE_COLUMNS)
    cursor = db.execute(
        f"INSERT INTO courses ({', '.join(COURSE_COLUMNS)}) VALUES ({marks})",
        _course_values(course),
    )
    course_id = cursor.lastrowid or 0
    _replace_parts(db, course_id, course.parts)
    return course_id


def _replace_parts(db: sqlite3.Connection, course_id: int, parts: tuple[Part, ...]) -> None:
    db.execute("DELETE FROM parts WHERE course_id = ?", [course_id])
    db.executemany(
        "INSERT INTO parts VALUES (?, ?, ?, ?, ?, ?, ?)",
        [
            (
                course_id,
                position,
                part.name,
                str(part.weight),
                _text(part.grade),
                part.only_if_helps,
                part.must_pass,
            )
            for position, part in enumerate(parts)
        ],
    )


def _course_values(course: Course) -> list[Any]:
    return [
        course.name,
        course.code,
        str(course.points),
        course.category_id,
        course.year,
        course.semester.value,
        course.result.value,
        _text(course.grade),
        _text(course.expected),
        course.extra,
    ]


def _course(row: sqlite3.Row, parts: tuple[Part, ...]) -> Course:
    return Course(
        id=row["id"],
        name=row["name"],
        code=row["code"],
        points=Decimal(row["points"]),
        category_id=row["category_id"],
        year=row["year"],
        semester=Semester(row["semester"]),
        result=Result(row["result"]),
        grade=_decimal(row["grade"]),
        expected=_decimal(row["expected"]),
        extra=bool(row["extra"]),
        parts=parts,
    )


def _part(row: sqlite3.Row) -> Part:
    return Part(
        name=row["name"],
        weight=Decimal(row["weight"]),
        grade=_decimal(row["grade"]),
        only_if_helps=bool(row["only_if_helps"]),
        must_pass=bool(row["must_pass"]),
    )


def _text(number: Decimal | None) -> str | None:
    return None if number is None else str(number)


def _decimal(text: str | None) -> Decimal | None:
    return None if text is None else Decimal(text)
