# Course Grades Tracker

A private grade book for students. It works out your average by your university's rules, tells you what you need on the next exam, and shows how far your degree has come.

It runs on your own computer, in English and Hebrew, and needs only Python.

![The overview: the average, the average by semester, the areas of the degree and the grades still needed](docs/images/overview.png)

*Every picture here shows the sample student that comes with the app, not a real person.*

## Start

You need [Python](https://www.python.org/downloads/) 3.10 or newer. There is nothing else to install.

```sh
git clone https://github.com/Noamshabat1/CourseGradesCalculator-Tracker.git
cd CourseGradesCalculator-Tracker
python start.py
```

The app opens in your browser. To look around first, choose **Look around with sample courses**.

On Windows, `py start.py` works too. On a Mac, use `python3 start.py`.

## What it does

- **Your average, worked out right.** Weighted by points, exact to the last digit. Repeated courses, passes, exemptions, failed courses and extra courses each count the way your university counts them.
- **What you need on the exam.** Split a course into its parts, such as an exam, exercises and a project, and see the grade you need for each result. Parts that count only if they help (magen) and parts you must pass are supported.
- **What it takes to reach your goal.** Set the average you want to finish with and see what you need in the points that are left.
- **What if.** Try grades without saving them, and see which retake would raise your average the most.
- **Your degree.** Points done and still needed in each area, and the average semester by semester.
- **Quick to fill.** Paste a table from a spreadsheet or your university's website, in English or Hebrew. You see what was understood before anything is added.
- **Yours to keep.** Save a backup, a CSV table or a printed list whenever you like.

| What the exam needs | Trying other grades |
| --- | --- |
| ![A course split into an exam, exercises and a project, with the exam grade needed for each result](docs/images/course.png) | ![The planner: a target average, grades to try and the retakes that help most](docs/images/planner.png) |

In Hebrew, the whole app runs from right to left. This is the dark look:

![The overview in Hebrew, in dark colors](docs/images/hebrew-dark.png)

## How the average is worked out

The rules it starts with are those of the Hebrew University of Jerusalem, from its [Teaching and Learning Regulations of 2023](https://studentsadmin.huji.ac.il/sites/default/files/minhalt/files/takanon2023english.pdf):

| Rule | Section |
| --- | --- |
| Each grade weighs by the points of its course | 9.1.1 |
| When a course is repeated, the last grade counts, even if it's lower | 9.1.1, 10.3 |
| A grade of 60 passes | 11.1.1 |
| "Fail" without a number counts as 54 | 9.1.2.2 |
| Passes, exemptions and extra courses stay out of the average | 9.2 |

When you split a course into parts, the grade they add up to is rounded to a whole number. The regulations have no rule for that, so you can turn it off.

Studying somewhere else? Change the passing grade, how repeated courses count, the rounding and the rest under **Settings**. This is your own calculation, not an official record, so your university's grade sheet has the last word.

## From the command line

Courses, averages, goals and files work without the browser too:

```sh
python start.py add "Linear Algebra" --points 6 --grade 84 --category Math
python start.py list --sort grade
python start.py summary
python start.py goal 88 --points 120
python start.py import courses.csv
python start.py export backup.json
```

`python start.py --help` lists every command. After `python -m pip install .` the command is simply `grades`.

## Where your grades are

They are saved in one file in your own user folder, never in this project's folder, so they can't end up on GitHub by accident. **Settings** shows the exact place. The app answers only to your own computer, and sends nothing anywhere.

## How it's built

```text
start.py                     starts the app
src/grades_tracker/
    core/                    the rules and the sums, with no files or screens in them
    storage/                 saves the grade book in SQLite
    transfer/                pasted tables, CSV files and backups
    tracker.py               everything the app can do; both ways in use it
    cli.py                   the command line
    web/                     a small local server, and the page in web/static
tests/
```

All the sums live in `core`. The browser asks for results and never works out a grade itself, so there is one set of rules, tested in one place.

Adding to it rarely means changing what's there:

| To add | Do this |
| --- | --- |
| Another university | add an entry to `PRESETS` in `core/rules.py`, and its name as `preset_<name>` in both files in `web/static/locales` |
| Another way to count repeated courses | add a function to `REPEAT_POLICIES` in `core/rules.py`, and its name as `repeated_<name>` in both files in `web/static/locales` |
| A column heading that imports should know | add it to `HEADINGS` in `transfer/table_import.py` |
| A language | add a file in `web/static/locales`, and a line in `LANGUAGES` in both `tracker.py` and `web/static/js/i18n.js` |
| A question the browser can ask | add a function with `@route` in `web/api.py` |

The server is Python's own, the database is SQLite, and the page uses [Preact](https://preactjs.com) and [htm](https://github.com/developit/htm), which are included. There is no build step.

## Tests

```sh
python -m pip install -e ".[dev]"
python -m pytest                              # rules, saving, importing, server, commands
python -m playwright install chromium         # once
python -m pytest -m browser                   # the app in a real browser
```

GitHub runs them on Windows, macOS and Linux for every change to `main` and every pull request.

## License

[MIT](LICENSE), by [Noam Shabat](https://github.com/Noamshabat1). The included [IBM Plex Sans](src/grades_tracker/web/static/fonts/LICENSE.txt) font and [Preact and htm](src/grades_tracker/web/static/vendor/LICENSES.txt) keep their own licenses.
