"""The average, checked against sums worked out by hand."""

from decimal import Decimal

import pytest
from helpers import book, course

from grades_tracker.core.gradebook import Status
from grades_tracker.core.models import Result, Semester
from grades_tracker.core.rules import Rules

D = Decimal


def status_of(gradebook):
    return [s.status for s in gradebook.standings]


def test_no_courses_means_no_average():
    assert book().totals.average is None


def test_courses_weigh_by_their_points():
    # (7*82 + 5*91 + 1.5*100) / 13.5 = 1179 / 13.5 = 87.333...
    totals = book(course("A", 7, 82), course("B", 5, 91), course("C", "1.5", 100)).totals
    assert totals.average == D("87.33")
    assert totals.earned == D("13.5")


def test_rounds_half_up_and_not_to_even():
    # (1*84 + 1*85.25) / 2 = 84.625
    assert book(course("A", 1, 84), course("B", 1, "85.25")).totals.average == D("84.63")


def test_unfinished_and_extra_courses_are_left_out():
    gradebook = book(course("A", 4, 90), course("B", 4), course("C", 4, 60, extra=True))
    assert gradebook.totals.average == D("90.00")
    assert gradebook.totals.earned == 4
    assert gradebook.totals.courses == 1
    assert status_of(gradebook) == [Status.COUNTED, Status.PENDING, Status.EXTRA]


def test_a_pass_gives_points_without_touching_the_average():
    totals = book(course("A", 4, 90), course("B", 2, result=Result.PASS)).totals
    assert totals.average == D("90.00")
    assert totals.earned == 6


def test_a_failed_grade_lowers_the_average_and_gives_no_points():
    totals = book(course("A", 4, 90), course("B", 4, 50)).totals
    assert totals.average == D("70.00")
    assert totals.earned == 4


def test_a_worded_fail_is_worth_54():
    assert book(course("A", 4, 90), course("B", 4, result=Result.FAIL)).totals.average == D("72.00")


def test_failed_courses_can_be_left_out():
    rules = Rules(failed_counts=False)
    assert book(course("A", 4, 90), course("B", 4, 50), rules=rules).totals.average == D("90.00")


@pytest.mark.parametrize(("grade", "earned"), [("59", 0), ("59.99", 0), ("60", 4)])
def test_the_pass_grade_itself_passes(grade, earned):
    assert book(course("A", 4, grade)).totals.earned == earned


class TestRepeatedCourses:
    first = course("Statistics", 5, 80, year=1)
    second = course("  statistics ", 5, 70, year=2)

    @pytest.mark.parametrize(
        ("policy", "average"), [("last", "70.00"), ("best", "80.00"), ("all", "75.00")]
    )
    def test_each_policy(self, policy, average):
        totals = book(self.first, self.second, rules=Rules(repeated=policy)).totals
        assert totals.average == D(average)
        assert totals.earned == 5, "the points of one course are given once"

    def test_the_order_of_entry_does_not_matter(self):
        assert book(self.second, self.first).totals.average == D("70.00")

    def test_the_replaced_attempt_is_marked(self):
        assert status_of(book(self.first, self.second)) == [Status.REPLACED, Status.COUNTED]

    def test_a_later_attempt_without_a_grade_replaces_nothing(self):
        assert book(self.first, course("Statistics", 5, year=2)).totals.average == D("80.00")

    def test_failing_the_last_attempt_takes_the_points_back(self):
        totals = book(self.first, course("Statistics", 5, 40, year=2)).totals
        assert (totals.average, totals.earned) == (D("40.00"), 0)

    def test_different_codes_are_different_courses(self):
        totals = book(
            course("Seminar", 4, 80, code="101"), course("Seminar", 4, 90, code="102")
        ).totals
        assert (totals.average, totals.earned) == (D("85.00"), 8)

    def test_a_renamed_course_with_the_same_code_is_one_course(self):
        totals = book(
            course("Algo", 4, 80, code="67504"), course("Algorithms", 4, 90, code="67504")
        ).totals
        assert (totals.average, totals.earned) == (D("90.00"), 4)

    def test_best_prefers_a_pass_over_a_fail(self):
        attempts = [course("X", 4, result=Result.PASS), course("X", 4, 50, year=2)]
        totals = book(*attempts, rules=Rules(repeated="best")).totals
        assert (totals.average, totals.earned) == (None, 4)


def test_each_semester_and_the_average_so_far():
    rows = book(
        course("A", 4, 80, year=1, semester=Semester.A),
        course("B", 4, 90, year=1, semester=Semester.B),
        course("A", 4, 100, year=2, semester=Semester.A),
    ).by_term()
    assert [row.in_term.average for row in rows] == [None, D("90.00"), D("100.00")], (
        "a replaced course is out"
    )
    # The retake replaces 80 only from the semester it was taken in.
    assert [row.until_now.average for row in rows] == [D("80.00"), D("85.00"), D("95.00")]


def test_semesters_run_in_the_order_of_the_year():
    rows = book(*(course(s.value, 1, 80, semester=s) for s in reversed(Semester))).by_term()
    assert [row.term.semester.value for row in rows] == ["A", "B", "year", "summer"]


def test_categories_add_up_separately():
    totals = book(
        course("A", 4, 80, category_id=1), course("B", 6, 90, category_id=1), course("C", 2, 100)
    ).by_category()
    assert (totals[1].average, totals[1].earned) == (D("86.00"), 10)
    assert totals[None].average == D("100.00")
