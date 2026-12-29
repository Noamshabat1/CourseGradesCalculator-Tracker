"""The command line: `grades list`, `grades add`, `grades summary` and more."""

from __future__ import annotations

import argparse
import io
import json
import sys
from collections.abc import Callable, Sequence
from dataclasses import asdict
from decimal import Decimal
from pathlib import Path
from typing import Any

from grades_tracker import __version__
from grades_tracker.core.errors import InvalidInput
from grades_tracker.core.gradebook import Gradebook, Standing, Status
from grades_tracker.core.models import Result, Semester
from grades_tracker.core.numbers import show
from grades_tracker.core.planning import Goal, GoalStatus, goal
from grades_tracker.storage.paths import data_folder
from grades_tracker.tracker import Tracker

SORTS: dict[str, Callable[[Standing], Any]] = {
    "time": lambda s: (s.course.term, s.course.id),
    "name": lambda s: s.course.name.casefold(),
    "points": lambda s: -s.course.points,
    "grade": lambda s: -(s.value if s.value is not None else Decimal(-1)),
}
NOTES = {
    Status.COUNTED: "",
    Status.FAILED: "failed",
    Status.PASSED: "no grade, points only",
    Status.PENDING: "not finished",
    Status.REPLACED: "replaced by another attempt",
    Status.EXTRA: "extra, not in the degree",
}


def main(arguments: Sequence[str] | None = None) -> int:
    _print_every_language()
    options = _parser().parse_args(arguments)
    folder = options.data or data_folder()
    try:
        return int(options.run(Tracker(folder), options) or 0)
    except InvalidInput as problem:
        print(problem, file=sys.stderr)
    except BrokenPipeError:  # the reader, such as `head`, had enough
        sys.stderr.close()
        return 0
    except (OSError, UnicodeDecodeError) as problem:
        print(f"That file can't be used: {problem}", file=sys.stderr)
    return 1


# Commands


def web(tracker: Tracker, options: argparse.Namespace) -> None:
    from grades_tracker.web.server import serve

    serve(tracker, port=options.port, open_browser=not options.no_browser)


def list_courses(tracker: Tracker, options: argparse.Namespace) -> None:
    names = _category_names(tracker)
    standings = [
        s
        for s in tracker.book().standings
        if not options.category
        or names.get(s.course.category_id, "").casefold() == options.category.casefold()
    ]
    rows = [
        [
            str(s.course.id),
            s.course.name,
            show(s.course.points),
            _grade(s),
            names.get(s.course.category_id, ""),
            f"{s.course.year} {s.course.semester.value}",
            NOTES[s.status],
        ]
        for s in sorted(standings, key=SORTS[options.sort])
    ]
    _print_table(["No.", "Course", "Points", "Grade", "Category", "Year", "Note"], rows)


def add(tracker: Tracker, options: argparse.Namespace) -> None:
    number = tracker.add_course(_course_changes(options))
    print(f"Added {options.name} as number {number}.")


def edit(tracker: Tracker, options: argparse.Namespace) -> None:
    course = tracker.store.course(options.number)
    tracker.update_course(options.number, {**asdict(course), **_course_changes(options)})
    print(f"Saved {options.name or course.name}.")


def remove(tracker: Tracker, options: argparse.Namespace) -> None:
    course = tracker.store.course(options.number)
    tracker.remove_course(options.number)
    print(f"Removed {course.name}.")


def summary(tracker: Tracker, _options: argparse.Namespace) -> None:
    book, degree = tracker.book(), tracker.degree()
    total = f" of {show(degree.total_points)}" if degree.total_points else ""
    print(f"Average: {_average(book)}")
    print(f"Points:  {show(book.totals.earned)}{total}\n")
    _print_table(
        ["Semester", "Average", "Overall so far"],
        [
            [
                f"Year {row.term.year}, {row.term.semester.value}",
                str(row.in_term.average or ""),
                str(row.until_now.average or ""),
            ]
            for row in book.by_term()
            if row.finished
        ],
    )
    names = {c.id: c for c in degree.categories}
    totals = book.by_category()
    if names:
        print()
        _print_table(
            ["Category", "Average", "Points", "Needed"],
            [
                [
                    category.name,
                    str(totals[key].average or "") if key in totals else "",
                    show(totals[key].earned) if key in totals else "0",
                    show(category.required_points) if category.required_points else "",
                ]
                for key, category in names.items()
            ],
        )
    plan = goal(book, degree)
    if plan:
        print(f"\n{describe_goal(plan)}")


def set_goal(tracker: Tracker, options: argparse.Namespace) -> None:
    degree = asdict(tracker.degree())
    degree["target_average"] = options.average
    if options.points is not None:
        degree["total_points"] = options.points
    tracker.save_degree(degree)
    plan = goal(tracker.book(), tracker.degree())
    print(describe_goal(plan) if plan else "Saved. Add --points with the points of your degree.")


def import_file(tracker: Tracker, options: argparse.Namespace) -> None:
    text = options.file.read_text(encoding="utf-8-sig")
    if options.file.suffix.lower() == ".json":
        tracker.restore(_json(text))
        print(f"Restored {len(tracker.store.courses())} courses.")
        return
    rows = tracker.read_table(text)
    new = [row.data for row, known in rows if not known and not row.problem]
    if new:
        tracker.add_courses(new)
    print(f"Added {len(new)} courses. {sum(known for _, known in rows)} were already there.")
    for row, _ in rows:
        if row.problem:
            print(f"Left out {row.data['name']}. {row.problem}")


def export_file(tracker: Tracker, options: argparse.Namespace) -> None:
    if options.file.suffix.lower() == ".json":
        text = json.dumps(tracker.to_backup(), ensure_ascii=False, indent=2)
    else:
        text = tracker.to_csv()
    options.file.write_text(text, encoding="utf-8", newline="")
    print(f"Saved {options.file}.")


def sample(tracker: Tracker, _options: argparse.Namespace) -> None:
    tracker.load_sample()
    print("Added sample courses. Run `summary` to look around, and `clear --yes` to remove them.")


def clear(tracker: Tracker, options: argparse.Namespace) -> int:
    if not options.yes:
        print("This removes every course. Add --yes to go ahead.", file=sys.stderr)
        return 1
    tracker.clear()
    print("Your grade book is empty.")
    return 0


def describe_goal(plan: Goal) -> str:
    left = show(plan.points_left)
    if plan.status is GoalStatus.DONE:
        return "You have all the points of your degree."
    if plan.status is GoalStatus.ON_TRACK:
        return f"Passing your last {left} points is enough to finish with {show(plan.target)}."
    if plan.status is GoalStatus.OUT_OF_REACH:
        return (
            f"{show(plan.target)} is out of reach now. "
            f"With 100 in your last {left} points you would finish with {plan.highest}."
        )
    return f"To finish with {show(plan.target)}, average {plan.needed} in your last {left} points."


# Reading the command


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="grades",
        description="A private grade book. Without a command it opens in your browser.",
    )
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument(
        "--data", type=Path, metavar="FOLDER", help="keep the grades in this folder"
    )
    parser.set_defaults(run=web, port=None, no_browser=False)
    commands = parser.add_subparsers(title="commands", metavar="")

    def command(name: str, run: Callable[..., Any], text: str) -> argparse.ArgumentParser:
        made = commands.add_parser(name, help=text, description=text)
        made.set_defaults(run=run)
        return made

    opened = command("web", web, "open the app in your browser")
    opened.add_argument("--port", type=int)
    opened.add_argument("--no-browser", action="store_true", help="only start the app")

    listed = command("list", list_courses, "list your courses")
    listed.add_argument("--sort", choices=list(SORTS), default="time")
    listed.add_argument("--category")

    added = command("add", add, "add a course")
    added.add_argument("name")
    _course_options(added, points_required=True)

    edited = command("edit", edit, "change a course")
    edited.add_argument("number", type=int, help="the number from `list`")
    edited.add_argument("--name")
    _course_options(edited)

    command("remove", remove, "remove a course").add_argument("number", type=int)
    command("summary", summary, "your average, semesters and degree")

    target = command("goal", set_goal, "set a target average and see what it takes")
    target.add_argument("average")
    target.add_argument("--points", help="the points of the whole degree")

    command(
        "import", import_file, "add courses from a CSV file, or restore a .json backup"
    ).add_argument("file", type=Path)
    command("export", export_file, "save a .csv table or a full .json backup").add_argument(
        "file", type=Path
    )
    command("sample", sample, "fill an empty grade book with sample courses")
    command("clear", clear, "remove every course").add_argument("--yes", action="store_true")
    return parser


def _course_options(parser: argparse.ArgumentParser, points_required: bool = False) -> None:
    parser.add_argument("--points", required=points_required)
    parser.add_argument("--grade", help='0 to 100, or "pass", "fail" or "none"')
    parser.add_argument("--category")
    parser.add_argument("--code")
    parser.add_argument("--year")
    parser.add_argument("--semester", choices=[semester.value for semester in Semester])


def _course_changes(options: argparse.Namespace) -> dict[str, Any]:
    keys = ("name", "points", "code", "year", "semester")
    changes = {key: getattr(options, key) for key in keys if getattr(options, key) is not None}
    if options.category is not None:
        changes.update(category=options.category, category_id=None)
    if options.grade is not None:
        words = {"pass": Result.PASS, "fail": Result.FAIL, "none": Result.PENDING}
        result = words.get(options.grade.lower(), Result.GRADE)
        changes.update(result=result, grade=options.grade if result is Result.GRADE else None)
    return changes


def _json(text: str) -> Any:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        raise InvalidInput("not_a_backup") from None


# Printing


def _average(book: Gradebook) -> str:
    average = book.totals.average
    return "no grades yet" if average is None else str(average)


def _grade(standing: Standing) -> str:
    course = standing.course
    if course.grade is not None:
        return show(course.grade)
    return {Result.PASS: "pass", Result.FAIL: "fail"}.get(course.result, "")


def _category_names(tracker: Tracker) -> dict[int | None, str]:
    return {category.id: category.name for category in tracker.degree().categories}


def _print_table(headers: list[str], rows: list[list[str]]) -> None:
    if not rows:
        print("Nothing here yet.")
        return
    keep = [i for i in range(len(headers)) if any(row[i] for row in rows)]
    lines = [[line[i] for i in keep] for line in [headers, *rows]]
    widths = [max(len(line[i]) for line in lines) for i in range(len(keep))]
    lines.insert(1, ["-" * width for width in widths])
    for line in lines:
        print(
            "  ".join(text.ljust(width) for text, width in zip(line, widths, strict=True)).rstrip()
        )


def _print_every_language() -> None:
    """Windows consoles may default to an encoding with no Hebrew in it."""
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8", errors="replace")
