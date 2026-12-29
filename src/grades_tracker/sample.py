"""A made-up student, to look around with before adding real courses."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import asdict
from importlib import resources
from typing import Any

from grades_tracker.core.models import Course, Degree
from grades_tracker.core.rules import HEBREW_UNIVERSITY
from grades_tracker.transfer import backup


def sample_grades(language: str) -> tuple[Degree, list[Course]]:
    text = resources.files("grades_tracker").joinpath("sample.json").read_text(encoding="utf-8")
    data = _in_language(json.loads(text), language)
    names = {category["id"]: category["name"] for category in data["degree"]["categories"]}
    degree, _rules, courses = backup.load(
        {
            "app": backup.APP,
            "version": backup.VERSION,
            "rules": asdict(HEBREW_UNIVERSITY),
            "degree": {
                **data["degree"],
                "categories": [{**category, "id": 0} for category in data["degree"]["categories"]],
            },
            "courses": [
                {**course, "category": names[course["category"]]} for course in data["courses"]
            ],
        }
    )
    return degree, courses


def _in_language(value: Any, language: str) -> Any:
    """Replace every {"en": ..., "he": ...} with the text in one language."""
    if isinstance(value, Mapping):
        if "en" in value:
            return value.get(language, value["en"])
        return {key: _in_language(item, language) for key, item in value.items()}
    if isinstance(value, list):
        return [_in_language(item, language) for item in value]
    return value
