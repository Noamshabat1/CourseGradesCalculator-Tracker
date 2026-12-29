from decimal import Decimal

import pytest

from grades_tracker.core.models import Part
from grades_tracker.core.parts import final_grade, forecast, needed_grade
from grades_tracker.core.rules import Rules

D = Decimal
RULES = Rules()


def part(weight, grade=None, name="Part", **more):
    return Part(name, D(weight), None if grade is None else D(grade), **more)


def test_weighted_parts():
    # 0.7*85 + 0.3*96 = 88.3
    assert final_grade([part(70, 85), part(30, 96)], RULES) == 88


def test_grades_round_half_up_or_stay_exact():
    parts = [part(50, 89), part(50, 90)]
    assert final_grade(parts, RULES) == 90
    assert final_grade(parts, Rules(whole_grades=False)) == D("89.50")


def test_no_final_grade_until_everything_that_counts_is_in():
    assert final_grade([part(70), part(30, 96)], RULES) is None
    assert final_grade([], RULES) is None


@pytest.mark.parametrize(("exercises", "final"), [(100, 84), (80, 80), (60, 80)])
def test_a_protective_part_only_ever_helps(exercises, final):
    assert final_grade([part(80, 80), part(20, exercises, only_if_helps=True)], RULES) == final


def test_only_the_protective_parts_that_help_are_used():
    parts = [part(60, 70), part(20, 100, only_if_helps=True), part(20, 72, only_if_helps=True)]
    # 100 helps: (60*70 + 20*100) / 80 = 77.5. 72 would pull that down, so it stays out.
    assert final_grade(parts, RULES) == 78


def test_an_ungraded_protective_part_does_not_block_the_grade():
    assert final_grade([part(80, 80), part(20, only_if_helps=True)], RULES) == 80


def test_failing_a_part_you_must_pass_fails_the_course():
    parts = [part(50, 55, must_pass=True), part(50, 100)]
    assert final_grade(parts, RULES) == 55


class TestNeeded:
    exam_left = (part(70, name="Exam"), part(30, 90, name="Exercises"))

    def test_the_lowest_grade_that_reaches_the_target(self):
        # 0.7x + 27 >= 84.5 (rounds to 85) means x >= 82.14
        assert needed_grade(self.exam_left, RULES, D(85)) == 83
        assert final_grade([part(70, 82), part(30, 90)], RULES) == 84
        assert final_grade([part(70, 83), part(30, 90)], RULES) == 85

    def test_out_of_reach(self):
        assert needed_grade(self.exam_left, RULES, D(98)) is None

    def test_a_perfect_grade_can_be_what_it_takes(self):
        assert needed_grade([part(50), part(50, 90)], RULES, D(95)) == 99

    def test_a_part_you_must_pass_sets_a_floor(self):
        parts = [part(50, must_pass=True), part(50, 100)]
        assert needed_grade(parts, RULES, D(60)) == 60

    def test_a_protective_part_lowers_what_is_needed(self):
        plain = needed_grade([part(80)], RULES, D(85))
        helped = needed_grade([part(80), part(20, 100, only_if_helps=True)], RULES, D(85))
        assert (plain, helped) == (85, 81)

    def test_forecast_puts_it_together(self):
        result = forecast(self.exam_left, RULES, [D(60), D(90)])
        assert result.so_far == D("90.00")
        assert result.final is None
        assert result.missing == ("Exam",)
        assert result.needed == ((D(60), 47), (D(90), 90))

    def test_nothing_is_needed_once_all_parts_are_in(self):
        result = forecast([part(100, 77)], RULES, [D(60)])
        assert (result.final, result.needed) == (77, ())
