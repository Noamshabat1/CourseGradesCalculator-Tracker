"""The app as a person uses it, in a real browser: python -m pytest -m browser

Needs `python -m playwright install chromium` once. GRADES_TEST_ENGINE picks firefox or
webkit instead, and GRADES_TEST_BROWSER points to a browser that is already installed.
"""

import json
import os
import threading
import time

import pytest

from grades_tracker.tracker import Tracker
from grades_tracker.web.server import RequestHandler, start_server

pytestmark = pytest.mark.browser
playwright_api = pytest.importorskip("playwright.sync_api")
expect = playwright_api.expect


@pytest.fixture(scope="module")
def browser():
    with playwright_api.sync_playwright() as playwright:
        engine = getattr(playwright, os.environ.get("GRADES_TEST_ENGINE", "chromium"))
        path = os.environ.get("GRADES_TEST_BROWSER")
        opened = engine.launch(executable_path=path, args=["--no-sandbox"] if path else [])
        yield opened
        opened.close()


@pytest.fixture
def server(tmp_path):
    running = start_server(Tracker(tmp_path / "data"), port=0)
    threading.Thread(target=running.serve_forever, args=[0.02], daemon=True).start()
    yield running
    running.shutdown()
    running.server_close()


@pytest.fixture
def page(browser, server):
    """A page that fails the test if the browser reports any error."""
    context = browser.new_context(viewport={"width": 1280, "height": 800})
    opened = context.new_page()
    errors = []
    opened.on("pageerror", lambda error: errors.append(str(error)))
    opened.goto(server.address)
    yield opened
    context.close()
    assert errors == []


@pytest.fixture
def sample(page):
    page.get_by_role("button", name="Look around with sample courses").click()
    expect(page.locator(".hero")).to_have_text("85.49")
    return page


def go(page, screen):
    page.get_by_role("navigation").get_by_role("link", name=screen).click()


def row(page, text):
    return page.locator("tr", has_text=text).first


def test_the_first_course(page):
    page.get_by_role("button", name="Add one course").click()
    page.get_by_label("Course name").fill("Logic")
    page.get_by_label("Points").fill("4")
    panel = page.get_by_role("dialog")
    panel.get_by_role("button", name="Add course").click()
    expect(panel.get_by_role("alert")).to_have_text("Grade: please fill this in.")
    page.get_by_label("Grade", exact=True).fill("87")
    page.keyboard.press("Enter")
    expect(page.locator(".hero")).to_have_text("87.00")
    page.reload()
    expect(page.locator(".hero")).to_have_text("87.00")


def test_changing_a_course_updates_the_average(sample):
    go(sample, "Courses")
    row(sample, "Game Theory").click()
    sample.get_by_label("Grade", exact=True).fill("100")
    sample.get_by_role("button", name="Save course").click()
    expect(sample.get_by_role("dialog")).to_have_count(0)
    expect(row(sample, "Game Theory")).to_contain_text("100")
    go(sample, "Overview")
    expect(sample.locator(".hero")).to_have_text("86.22")


def test_removing_can_be_undone(sample):
    go(sample, "Courses")
    row(sample, "Game Theory").click()
    sample.get_by_role("button", name="Remove course").click()
    expect(sample.get_by_text("Game Theory was removed.")).to_be_visible()
    expect(sample.locator("tr", has_text="Game Theory")).to_have_count(0)
    sample.get_by_role("button", name="Undo").click()
    expect(row(sample, "Game Theory")).to_contain_text("91")


def test_unsaved_changes_are_not_lost_by_accident(sample):
    go(sample, "Courses")
    row(sample, "Game Theory").click()
    sample.get_by_label("Course name").fill("Something else")
    sample.keyboard.press("Escape")
    expect(sample.get_by_text("Your changes aren't saved.")).to_be_visible()
    sample.get_by_role("button", name="Keep editing").click()
    expect(sample.get_by_label("Course name")).to_have_value("Something else")
    sample.keyboard.press("Escape")
    sample.get_by_role("button", name="Leave without saving").click()
    expect(row(sample, "Game Theory")).to_be_visible()


def test_what_the_exam_needs_and_using_the_result(sample):
    row(sample, "Econometrics").click()
    needed = sample.locator(".needed")
    expect(needed).to_contain_text("What you need on: Final exam")
    expect(needed.locator("dd")).to_have_text(["60", "60", "72", "89", "98"])
    sample.locator(".part").first.get_by_label("Grade").fill("90")
    needed.get_by_role("button", name="Use 90 as the grade").click()
    sample.get_by_role("button", name="Save course").click()
    go(sample, "Courses")
    expect(row(sample, "Econometrics")).to_contain_text("90")


def test_pasting_a_hebrew_table(page):
    page.get_by_role("button", name="Paste a table").click()
    page.get_by_label("Your table").fill(
        'שם הקורס\tנ"ז\tציון\tסוג\n'
        'חדו"א 1\t7\t81\tמתמטיקה\n'
        "לוגיקה\t5\t93\tמתמטיקה\n"
        "שגוי\t4\t900\tמתמטיקה"
    )
    expect(page.get_by_text("Grade: use a number from 0 to 100.")).to_be_visible()
    page.get_by_role("button", name="Add 2 courses").click()
    expect(page.locator(".hero")).to_have_text("86.00")
    expect(page.get_by_role("cell", name="מתמטיקה")).to_be_visible()


def test_a_csv_file_from_hebrew_excel(page):
    page.get_by_role("button", name="Paste a table").click()
    page.locator("input[type=file]").set_input_files(
        {
            "name": "grades.csv",
            "mimeType": "text/csv",
            "buffer": "קורס,נקודות,ציון\nלוגיקה,5,93\n".encode("windows-1255"),
        }
    )
    page.get_by_role("button", name="Add 1 course").click()
    expect(page.locator(".hero")).to_have_text("93.00")


def test_planner(sample):
    go(sample, "Planner")
    sample.get_by_label("Average you want").fill("95")
    sample.keyboard.press("Enter")
    expect(sample.get_by_text("95 is out of reach now.")).to_be_visible()
    result = sample.locator(".what-if-result")
    expect(result).to_contain_text("85.88")
    sample.get_by_label("Grade to try in History of Jazz").fill("100")
    expect(result).to_contain_text("86.34")
    sample.get_by_label("Grade to try in History of Jazz").fill("abc")
    expect(result).to_contain_text("isn't a number")
    sample.get_by_role("button", name="Clear grades").click()
    expect(result).to_contain_text("85.49")
    expect(row(sample, "+1.94")).to_contain_text("Mathematics for Economists")


def test_rules_change_the_average(sample):
    go(sample, "Settings")
    sample.get_by_label("When a course is taken again").select_option("all")
    expect(sample.get_by_label("University")).to_have_value("custom")
    sample.get_by_role("button", name="Save rules").click()
    expect(sample.get_by_text("Saved.")).to_be_visible()
    go(sample, "Overview")
    expect(sample.locator(".hero")).to_have_text("84.17")


def test_degree_areas(sample):
    go(sample, "Settings")
    sample.get_by_role("button", name="Add an area").click()
    sample.get_by_label("Area", exact=True).last.fill("Economics")
    save = sample.get_by_role("button", name="Save degree")
    save.click()
    expect(sample.get_by_text('"Economics" is already on the list.')).to_be_visible()
    sample.get_by_label("Area", exact=True).last.fill("Languages")
    save.click()
    go(sample, "Overview")
    expect(sample.get_by_role("cell", name="Languages")).to_be_visible()


def test_backup_and_restore(page, tmp_path):
    page.get_by_role("button", name="Paste a table").click()
    page.get_by_label("Your table").fill("Course,Points,Grade\nLogic,5,93")
    page.get_by_role("button", name="Add 1 course").click()
    go(page, "Settings")
    with page.expect_download() as download:
        page.get_by_role("link", name="Save a backup").click()
    saved = tmp_path / "backup.json"
    download.value.save_as(saved)
    assert json.loads(saved.read_text(encoding="utf-8"))["courses"][0]["name"] == "Logic"
    page.get_by_role("button", name="Remove all courses").click()
    page.get_by_role("button", name="Remove all courses").click()
    expect(page.get_by_text("All courses were removed.")).to_be_visible()
    page.locator("input[type=file]").set_input_files(saved)
    expect(page.get_by_text("1 course restored.")).to_be_visible()


def test_hebrew_runs_right_to_left(page):
    page.get_by_role("button", name="עברית").click()
    expect(page.locator("html")).to_have_attribute("dir", "rtl")
    page.get_by_role("button", name="סיור עם קורסים לדוגמה").click()
    expect(page.get_by_text("51 מתוך 120 נקודות זכות")).to_be_visible()


@pytest.mark.parametrize("width", [390, 768, 1280])
@pytest.mark.parametrize("language", ["en", "he"])
def test_nothing_spills_over_the_edge(server, browser, width, language):
    server.tracker.save_preferences({"language": language})
    server.tracker.load_sample()
    page = browser.new_page(viewport={"width": width, "height": 800})
    for screen in ("overview", "courses", "planner", "settings"):
        page.goto(f"{server.address}/#{screen}")
        page.wait_for_selector(".block")
        spill = page.evaluate("document.documentElement.scrollWidth - innerWidth")
        assert spill <= 0, f"{screen} is {spill}px too wide"
    page.close()


def test_keyboard_only(sample):
    go(sample, "Courses")
    sample.get_by_role("button", name="Game Theory").focus()
    sample.keyboard.press("Enter")
    expect(sample.get_by_role("dialog")).to_be_visible()
    sample.keyboard.press("Escape")
    expect(sample.get_by_role("dialog")).to_have_count(0)


def test_nothing_moves_after_it_appears(browser, server, monkeypatch):
    """Text must not change size, and move the buttons, when the fonts arrive late."""
    send_file = RequestHandler._send_file

    def send_fonts_late(handler, path):
        if path.endswith(".woff2"):
            time.sleep(0.4)
        send_file(handler, path)

    monkeypatch.setattr(RequestHandler, "_send_file", send_fonts_late)
    page = browser.new_page()
    page.goto(server.address, wait_until="commit")
    button = page.get_by_role("button", name="Look around with sample courses")
    button.wait_for()
    first = button.bounding_box()
    page.wait_for_timeout(1200)
    assert button.bounding_box() == first
    page.close()


def test_a_printed_list_has_the_average_and_no_buttons(sample):
    go(sample, "Courses")
    sample.emulate_media(media="print")
    expect(sample.locator(".on-paper")).to_contain_text("Average: 85.49")
    expect(sample.locator(".on-paper")).to_contain_text("51 of 120 points done")
    expect(sample.get_by_role("button", name="Paste a table")).to_be_hidden()
