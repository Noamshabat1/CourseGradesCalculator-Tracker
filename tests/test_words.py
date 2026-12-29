"""Every word on screen exists in every language."""

import json
import re
from pathlib import Path

import pytest

import grades_tracker
from grades_tracker.core.errors import MESSAGES
from grades_tracker.core.models import Result, Semester
from grades_tracker.core.planning import GoalStatus
from grades_tracker.core.rules import PRESETS, REPEAT_POLICIES
from grades_tracker.tracker import LANGUAGES

STATIC = Path(grades_tracker.__file__).parent / "web" / "static"
WORDS = {
    file.stem: json.loads(file.read_text(encoding="utf-8"))
    for file in (STATIC / "locales").glob("*.json")
}
SCRIPTS = "\n".join(file.read_text(encoding="utf-8") for file in (STATIC / "js").rglob("*.js"))


def blanks(text):
    texts = text.values() if isinstance(text, dict) else [text]
    return set(re.findall(r"\{(\w+)\}", " ".join(texts)))


def test_languages_have_the_same_words():
    on_page = re.findall(r'(\w+): \{ name: "[^"]+", dir: "(\w+)" \}', SCRIPTS)
    assert dict(on_page) == LANGUAGES
    assert set(WORDS) == set(LANGUAGES)
    assert WORDS["en"].keys() == WORDS["he"].keys()


def test_blanks_to_fill_in_match():
    # {count} may be missing where a language says "one course" in words.
    different = [
        key
        for key, text in WORDS["en"].items()
        if blanks(text) - {"count"} != blanks(WORDS["he"][key]) - {"count"}
    ]
    assert different == []


def test_every_word_the_screens_ask_for_exists():
    asked = set(re.findall(r'\bt\(\s*"(\w+)"', SCRIPTS))
    assert len(asked) > 80
    assert asked - WORDS["en"].keys() == set()


@pytest.mark.parametrize(
    ("prefix", "names"),
    [
        ("problem", MESSAGES),
        ("result", [result.value for result in Result]),
        ("semester", [semester.value for semester in Semester]),
        ("term", [semester.value for semester in Semester]),
        ("short_term", [semester.value for semester in Semester]),
        ("goal", [status.value for status in GoalStatus]),
        ("preset", [*PRESETS, "custom"]),
        ("repeated", REPEAT_POLICIES),
    ],
)
def test_words_that_are_put_together_exist(prefix, names):
    assert [name for name in names if f"{prefix}_{name}" not in WORDS["en"]] == []


def test_every_field_that_can_be_wrong_has_a_name():
    source = Path(grades_tracker.__file__).parent
    code = "\n".join(file.read_text(encoding="utf-8") for file in source.rglob("*.py"))
    fields = set(re.findall(r'InvalidInput\(\s*"\w+",\s*"(\w+)"', code))
    fields |= set(
        re.findall(r'(?:_text|_whole|_choice|parse_\w+)\([^"\n]*"\w+"\)?[^"\n]*, "(\w+)"', code)
    )
    assert len(fields) > 10
    assert [name for name in fields if f"field_{name}" not in WORDS["en"]] == []
