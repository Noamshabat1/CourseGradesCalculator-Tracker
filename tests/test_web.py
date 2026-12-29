"""The server: what it answers, and who it refuses."""

import http.client
import json
import socket
import threading
import time

import pytest

from grades_tracker.web.server import start_server


@pytest.fixture
def server(tracker):
    running = start_server(tracker, port=0)
    threading.Thread(target=running.serve_forever, args=[0.02], daemon=True).start()
    yield running
    running.shutdown()
    running.server_close()


@pytest.fixture
def call(server):
    def send(method, path, body=None, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=10)
        given = {"Content-Type": "application/json", **(headers or {})}
        connection.request(method, path, None if body is None else json.dumps(body), given)
        response = connection.getresponse()
        text = response.read().decode()
        connection.close()
        is_json = response.headers["Content-Type"].startswith("application/json")
        return response.status, json.loads(text) if is_json else text

    return send


def test_a_course_from_start_to_end(call):
    status, state = call(
        "POST",
        "/api/courses",
        {"courses": [{"name": "Logic", "points": 4, "result": "grade", "grade": 80}]},
    )
    assert (status, state["totals"]["average"]) == (200, "80.00")
    (number,) = state["added"]
    changed = {"name": "Logic", "points": 4, "result": "grade", "grade": 95}
    assert call("PUT", f"/api/courses/{number}", changed)[1]["totals"]["average"] == "95.00"
    assert call("DELETE", f"/api/courses/{number}")[1]["courses"] == []


def test_the_state_of_the_sample_student(call):
    state = call("POST", "/api/sample", {})[1]
    assert state["sample"] is True
    assert state["goal"] == {
        "status": "needs",
        "target": "88",
        "points_left": "69",
        "needed": "89.79",
        "lowest": "70.58",
        "highest": "93.97",
    }
    # What the semesters earned adds up to what the degree earned.
    assert sum(float(term["earned"]) for term in state["terms"]) == float(state["totals"]["earned"])
    econometrics = next(c for c in state["courses"] if c["name"] == "Econometrics")
    assert econometrics["forecast"]["missing"] == ["Final exam"]


def test_questions_change_nothing(call):
    before = call("POST", "/api/sample", {})[1]
    number = before["courses"][0]["id"]
    assert call("POST", "/api/what-if", {"grades": {str(number): "100"}})[1]["average"] == "87.45"
    assert call("POST", "/api/retakes", {"grade": 90})[1][0]["change"] == "1.94"
    parts = [{"name": "Exam", "weight": 100}]
    assert call("POST", "/api/forecast", {"parts": parts})[1]["needed"][0] == {
        "target": "60",
        "grade": 60,
    }
    assert call("GET", "/api/state")[1] == before


def test_reading_a_table_first_shows_and_then_adds(call):
    rows = call(
        "POST", "/api/read-table", {"text": "Course,Points,Grade,Type\nLogic,4,80,CS\nX,4,900,CS\n"}
    )[1]
    assert [row["problem"] and row["problem"]["code"] for row in rows] == [None, "out_of_range"]
    state = call("POST", "/api/courses", {"courses": rows[:1]})[1]
    assert state["degree"]["categories"][0]["name"] == "CS"


@pytest.mark.parametrize(
    ("method", "path", "body", "status", "code"),
    [
        ("POST", "/api/courses", {"courses": [{"name": "", "points": 4}]}, 400, "required"),
        ("POST", "/api/courses", {"courses": "x"}, 400, "nothing_to_import"),
        ("PUT", "/api/courses/9", {"name": "A", "points": 4}, 404, "not_found"),
        ("DELETE", "/api/courses/9", None, 404, "not_found"),
        ("POST", "/api/restore", {"app": "other"}, 400, "not_a_backup"),
        ("GET", "/api/nothing", None, 404, "not_found"),
    ],
)
def test_problems_have_a_code(call, method, path, body, status, code):
    answer = call(method, path, body)
    assert (answer[0], answer[1]["code"]) == (status, code)


@pytest.mark.parametrize(
    ("method", "headers"),
    [
        ("GET", {"Host": "evil.example"}),
        ("POST", {"Origin": "https://evil.example"}),
        ("POST", {"Content-Type": "text/plain"}),
    ],
)
def test_other_websites_are_refused(call, tracker, method, headers):
    status, _ = call(method, "/api/sample" if method == "POST" else "/api/state", {}, headers)
    assert status == 403
    assert tracker.store.courses() == []


@pytest.mark.parametrize(
    ("path", "content_type", "length", "status"),
    [
        ("/api/sample", "text/plain", 200_000, 403),
        ("/nothing", "application/json", 200_000, 404),
        ("/api/sample", "application/json", 5_200_000, 400),
    ],
)
def test_a_refusal_arrives_even_when_the_body_is_slow(server, path, content_type, length, status):
    with socket.create_connection(("127.0.0.1", server.server_port), timeout=10) as connection:
        head = (
            f"POST {path} HTTP/1.1\r\nHost: 127.0.0.1:{server.server_port}\r\n"
            f"Content-Type: {content_type}\r\nContent-Length: {length}\r\n\r\n"
        )
        connection.sendall(head.encode())
        for _ in range(4):
            time.sleep(0.05)
            connection.sendall(b" " * (length // 4))
        assert connection.recv(100).startswith(f"HTTP/1.1 {status} ".encode())


@pytest.mark.parametrize(
    "path", ["/../server.py", "/%2e%2e/server.py", "/js/../../server.py", "/js"]
)
def test_only_the_files_of_the_page_are_served(call, path):
    assert call("GET", path)[0] == 404


def test_the_page_starts_in_the_saved_language(call):
    assert '<html lang="en" dir="ltr"' in call("GET", "/")[1]
    call("PUT", "/api/preferences", {"language": "he", "theme": "dark"})
    assert '<html lang="he" dir="rtl" data-theme="dark"' in call("GET", "/")[1]


def test_a_second_copy_takes_another_port(server, tracker):
    second = start_server(tracker)
    third = start_server(tracker)
    assert second.server_port != third.server_port
    second.server_close()
    third.server_close()
