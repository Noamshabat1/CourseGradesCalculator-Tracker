from decimal import Decimal

from helpers import book, course

from grades_tracker.core.models import Degree, Part, Result
from grades_tracker.core.planning import GoalStatus, goal, projected, retakes, with_grades
from grades_tracker.core.rules import Rules

D = Decimal


def degree(total=100, target=85):
    return Degree(total_points=D(total), target_average=D(target))


class TestGoal:
    def test_needs_both_targets(self):
        assert goal(book(), Degree(total_points=D(100))) is None
        assert goal(book(), Degree(target_average=D(80))) is None

    def test_the_average_needed_on_what_is_left(self):
        # 40 points at 80, 60 left: (85*100 - 3200) / 60 = 88.333...
        plan = goal(book(course("A", 40, 80)), degree())
        assert plan.status is GoalStatus.NEEDS
        assert plan.points_left == 60
        assert plan.needed == D("88.34"), "rounded up, so reaching it is enough"
        assert (plan.lowest, plan.highest) == (D("68.00"), D("92.00"))

    def test_reaching_exactly_what_is_needed_reaches_the_target(self):
        done = course("A", 40, 80)
        plan = goal(book(done), degree())
        assert book(done, course("B", 60, plan.needed)).totals.average >= D(85)

    def test_out_of_reach(self):
        plan = goal(book(course("A", 80, 70)), degree(target=90))
        assert (plan.status, plan.needed, plan.highest) == (
            GoalStatus.OUT_OF_REACH,
            None,
            D("76.00"),
        )

    def test_on_track_when_passing_is_enough(self):
        assert goal(book(course("A", 90, 95)), degree(target=80)).status is GoalStatus.ON_TRACK

    def test_done(self):
        assert goal(book(course("A", 100, 95)), degree()).status is GoalStatus.DONE

    def test_a_failed_course_will_be_taken_again(self):
        plan = goal(book(course("A", 50, 90), course("B", 10, 40)), degree())
        assert plan.points_left == 50
        assert plan.needed == D("80.00")

    def test_a_pass_uses_up_points_but_not_the_average(self):
        plan = goal(book(course("A", 40, 80), course("P", 20, result=Result.PASS)), degree())
        # (85*80 - 3200) / 40 = 90
        assert (plan.points_left, plan.needed) == (40, D("90.00"))


def test_trying_other_grades_leaves_the_real_ones_alone():
    real = book(course("A", 4, 80), course("B", 4))
    assert with_grades(real, {1: D(90), 2: D(100)}).totals.average == D("95.00")
    assert real.totals.average == D("80.00")


def test_projection_uses_guesses_and_finished_parts():
    parts = (Part("Exam", D(100), D(90)),)
    gradebook = book(
        course("A", 4, 80),
        course("B", 4, expected=D(100)),
        course("C", 4, parts=parts),
        course("D", 4),
    )
    assert projected(gradebook).totals.average == D("90.00")


class TestRetakes:
    def test_biggest_gain_first(self):
        options = retakes(
            book(course("Small", 2, 60), course("Big", 8, 70), course("Good", 10, 95)), D(90)
        )
        assert [option.course.name for option in options] == ["Big", "Small"]
        assert options[0].change == D("8.00")  # 8 points, 20 better, over 20 points

    def test_nothing_to_suggest_without_grades(self):
        assert retakes(book(), D(90)) == []

    def test_a_retake_counts_beside_the_old_grade_when_all_attempts_do(self):
        options = retakes(book(course("A", 5, 60), rules=Rules(repeated="all")), D(80))
        assert options[0].average == D("70.00")
