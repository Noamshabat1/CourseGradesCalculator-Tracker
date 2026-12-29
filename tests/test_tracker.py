"""Saving, changing, backing up: the things that must never lose a grade."""

import json
from decimal import Decimal

import pytest

from grades_tracker.core.errors import InvalidInput, NotFound
from grades_tracker.core.rules import HEBREW_UNIVERSITY, PRESETS, preset_of
from grades_tracker.tracker import Tracker

PARTS = [
    {"name": "Exam", "weight": "70", "must_pass": True},
    {"name": "Exercises", "weight": "30", "grade": "95.5", "only_if_helps": True},
]


def test_everything_survives_a_restart(tmp_path):
    tracker = Tracker(tmp_path)
    number = tracker.add_course(
        {"name": "אלגוריתמים", "points": "4.5", "category": "CS", "year": 2, "semester": "B",
         "code": "67504", "expected": "88", "parts": PARTS}
    )  # fmt: skip
    again = Tracker(tmp_path)
    course = again.store.course(number)
    assert (course.name, course.points, course.code) == ("אלגוריתמים", Decimal("4.5"), "67504")
    assert (course.year, course.semester.value, course.expected) == (2, "B", 88)
    assert course.parts[1].grade == Decimal("95.5")
    assert course.parts[0].must_pass and course.parts[1].only_if_helps
    assert [c.name for c in again.degree().categories] == ["CS"]


def test_changing_and_removing(tracker):
    number = tracker.add_course({"name": "A", "points": 4, "parts": PARTS})
    tracker.update_course(number, {"name": "B", "points": 5, "result": "grade", "grade": 90})
    course = tracker.store.course(number)
    assert (course.name, course.grade, course.parts) == ("B", 90, ())
    tracker.remove_course(number)
    assert tracker.store.courses() == []


@pytest.mark.parametrize("action", ["update_course", "remove_course"])
def test_a_course_that_is_not_there(tracker, action):
    arguments = [{"name": "A", "points": 1}] if action == "update_course" else []
    with pytest.raises(NotFound):
        getattr(tracker, action)(99, *arguments)


@pytest.mark.parametrize(
    ("change", "code", "field"),
    [
        ({"name": "  "}, "required", "name"),
        ({"name": "x" * 201}, "too_long", "name"),
        ({"points": ""}, "required", "points"),
        ({"points": "-1"}, "out_of_range", "points"),
        ({"points": "abc"}, "not_a_number", "points"),
        ({"points": "NaN"}, "not_a_number", "points"),
        ({"result": "grade", "grade": "900"}, "out_of_range", "grade"),
        ({"result": "grade", "grade": ""}, "required", "grade"),
        ({"semester": "Z"}, "unknown_choice", "semester"),
        ({"year": 0.5}, "not_a_number", "year"),
        ({"category_id": 77}, "not_found", "category"),
        ({"parts": [{"name": "Exam", "weight": 0}]}, "no_weight", "part_weight"),
        ({"parts": PARTS * 11}, "too_many", "parts"),
    ],
)
def test_wrong_input_is_refused_and_nothing_is_saved(tracker, change, code, field):
    with pytest.raises(InvalidInput) as problem:
        tracker.add_course({"name": "A", "points": 4, **change})
    assert (problem.value.code, problem.value.field) == (code, field)
    assert tracker.store.courses() == []


def test_a_comma_works_as_a_decimal_point(tracker):
    number = tracker.add_course({"name": "A", "points": "1,5"})
    assert tracker.store.course(number).points == Decimal("1.5")


def test_several_courses_are_added_together_or_not_at_all(tracker):
    with pytest.raises(InvalidInput):
        tracker.add_courses([{"name": "Good", "points": 4}, {"name": "Bad", "points": "x"}])
    assert tracker.store.courses() == []


class TestDegree:
    def test_renaming_a_category_keeps_its_courses(self, tracker):
        number = tracker.add_course({"name": "A", "points": 4, "category": "Maths"})
        category = tracker.degree().categories[0]
        tracker.save_degree({"categories": [{"id": category.id, "name": "Mathematics"}]})
        assert tracker.store.course(number).category_id == category.id
        assert tracker.degree().categories[0].name == "Mathematics"

    def test_removing_a_category_keeps_the_course(self, tracker):
        number = tracker.add_course({"name": "A", "points": 4, "category": "Maths"})
        tracker.save_degree({"categories": []})
        assert tracker.store.course(number).category_id is None

    def test_names_can_be_swapped(self, tracker):
        tracker.save_degree({"categories": [{"name": "A"}, {"name": "B"}]})
        first, second = tracker.degree().categories
        tracker.save_degree(
            {"categories": [{"id": first.id, "name": "B"}, {"id": second.id, "name": "A"}]}
        )
        assert [c.name for c in tracker.degree().categories] == ["B", "A"]

    def test_the_same_name_twice_is_refused(self, tracker):
        with pytest.raises(InvalidInput, match="already"):
            tracker.save_degree({"categories": [{"name": "Maths"}, {"name": "maths"}]})


def test_rules_are_saved_and_recognized(tracker):
    assert tracker.store.rules() == HEBREW_UNIVERSITY
    tracker.save_rules({**vars(HEBREW_UNIVERSITY), "repeated": "best"})
    assert tracker.store.rules().repeated == "best"
    assert preset_of(tracker.store.rules()) == "custom"
    tracker.save_rules(vars(PRESETS["huji"]))
    assert preset_of(tracker.store.rules()) == "huji"


def test_preferences(tracker):
    tracker.save_preferences({"language": "he"})
    assert tracker.preferences() == {"language": "he", "theme": "system"}
    with pytest.raises(InvalidInput):
        tracker.save_preferences({"theme": "neon"})


class TestBackup:
    def test_a_backup_brings_everything_back(self, full_tracker, tmp_path):
        saved = json.loads(json.dumps(full_tracker.to_backup()))
        other = Tracker(tmp_path / "other")
        other.restore(saved)
        assert other.to_backup() == saved
        assert other.book().totals == full_tracker.book().totals

    @pytest.mark.parametrize(
        ("damage", "code"),
        [
            (lambda data: [], "not_a_backup"),
            (lambda data: {**data, "app": "other"}, "not_a_backup"),
            (lambda data: {**data, "version": 2}, "newer_backup"),
            (lambda data: {**data, "courses": "x"}, "not_a_backup"),
            (lambda data: {**data, "courses": [{"name": "A", "points": "x"}]}, "not_a_number"),
        ],
    )
    def test_a_damaged_backup_changes_nothing(self, full_tracker, damage, code):
        before = full_tracker.to_backup()
        with pytest.raises(InvalidInput) as problem:
            full_tracker.restore(damage(before))
        assert problem.value.code == code
        assert full_tracker.to_backup() == before

    def test_clearing_leaves_a_copy_that_can_be_restored(self, tracker):
        tracker.add_course({"name": "A", "points": 4, "category": "CS"})
        before = tracker.to_backup()
        tracker.clear()
        assert tracker.store.courses() == []
        (copy,) = (tracker.folder / "backups").iterdir()
        tracker.restore(json.loads(copy.read_text(encoding="utf-8")))
        assert tracker.to_backup() == before


class TestSample:
    @pytest.mark.parametrize("language", ["en", "he"])
    def test_in_each_language(self, tracker, language):
        tracker.save_preferences({"language": language})
        tracker.load_sample()
        assert tracker.is_sample()
        assert tracker.book().totals.average == Decimal("85.49")

    def test_never_mixes_with_real_courses(self, tracker):
        tracker.add_course({"name": "Mine", "points": 4})
        with pytest.raises(InvalidInput):
            tracker.load_sample()
        assert len(tracker.store.courses()) == 1

    def test_clearing_it_leaves_nothing_behind(self, full_tracker):
        full_tracker.clear()
        assert not full_tracker.is_sample()
        assert full_tracker.degree().categories == ()
        assert not (full_tracker.folder / "backups").exists()
