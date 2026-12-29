"""A small server that only this computer can reach."""

from __future__ import annotations

import json
import sys
import traceback
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from grades_tracker.core.errors import InvalidInput, NotFound
from grades_tracker.tracker import Tracker
from grades_tracker.web import api

HOST = "127.0.0.1"
FIRST_PORT = 8765
PORTS_TO_TRY = 20
LARGEST_BODY = 5_000_000
STATIC = Path(__file__).parent / "static"

# Written out because Windows can have its own, wrong, idea of what a .js file is.
CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".woff2": "font/woff2",
}
SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; "
        "img-src 'self' data:; connect-src 'self'; base-uri 'none'; form-action 'none'; "
        "frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64  # a page opens many connections at once
    # On Windows, reusing an address would let two copies of the app share one port.
    allow_reuse_address = sys.platform != "win32"

    def __init__(self, tracker: Tracker, port: int) -> None:
        self.tracker = tracker
        super().__init__((HOST, port), RequestHandler)

    @property
    def address(self) -> str:
        return f"http://{HOST}:{self.server_port}"


class RequestHandler(BaseHTTPRequestHandler):
    server: Server
    protocol_version = "HTTP/1.1"
    wbufsize = -1  # send the headers and the body together
    disable_nagle_algorithm = True

    def do_GET(self) -> None:
        self._answer("GET")

    def do_POST(self) -> None:
        self._answer("POST")

    def do_PUT(self) -> None:
        self._answer("PUT")

    def do_DELETE(self) -> None:
        self._answer("DELETE")

    def _answer(self, method: str) -> None:
        path = self.path.partition("?")[0]
        if not self._is_from_this_app(method):
            self._refuse("forbidden", HTTPStatus.FORBIDDEN)
        elif path.startswith("/api/"):
            self._answer_api(method, path)
        elif method == "GET":
            self._send_file(path)
        else:
            self._refuse("not_found", HTTPStatus.NOT_FOUND)

    def _is_from_this_app(self, method: str) -> bool:
        """Keep other websites out, even ones that point their own name at this computer."""
        hosts = {f"{HOST}:{self.server.server_port}", f"localhost:{self.server.server_port}"}
        if self.headers.get("Host") not in hosts:
            return False
        if method == "GET":
            return True
        origin = self.headers.get("Origin")
        is_json = self.headers.get("Content-Type", "").startswith("application/json")
        return is_json and (origin is None or origin.removeprefix("http://") in hosts)

    def _answer_api(self, method: str, path: str) -> None:
        try:
            body = self._read_body()
            found = api.find(method, path)
            if found is None:
                self._send_json({"code": "not_found"}, HTTPStatus.NOT_FOUND)
                return
            handler, number = found
            answer = handler(self.server.tracker, api.Request(body, number))
        except NotFound as problem:
            self._send_problem(problem, HTTPStatus.NOT_FOUND)
        except InvalidInput as problem:
            self._send_problem(problem, HTTPStatus.BAD_REQUEST)
        except (ValueError, TypeError, AttributeError):
            traceback.print_exc()
            self._send_json({"code": "bad_request"}, HTTPStatus.BAD_REQUEST)
        except Exception:
            traceback.print_exc()
            self._send_json({"code": "unexpected"}, HTTPStatus.INTERNAL_SERVER_ERROR)
        else:
            if isinstance(answer, api.File):
                name = {"Content-Disposition": f'attachment; filename="{answer.name}"'}
                content_type = f"{answer.content_type}; charset=utf-8"
                self._send(answer.text.encode(), content_type, headers=name)
            else:
                self._send_json(answer)

    def _read_body(self) -> Any:
        length = self._body_length()
        if length > LARGEST_BODY:
            self._skip_body()
            self.close_connection = True
            raise InvalidInput("too_many", "characters", max=LARGEST_BODY)
        return json.loads(self.rfile.read(length)) if length else None

    def _body_length(self) -> int:
        length = self.headers.get("Content-Length", "")
        return int(length) if length.isdecimal() else 0

    def _skip_body(self) -> None:
        """Closing while the body is still arriving can lose the answer, mostly on Windows."""
        left = min(self._body_length(), 4 * LARGEST_BODY)
        while left > 0 and (part := self.rfile.read(min(left, 65_536))):
            left -= len(part)

    def _refuse(self, code: str, status: HTTPStatus) -> None:
        self._skip_body()
        self.close_connection = True
        self._send_json({"code": code}, status)

    def _send_file(self, path: str) -> None:
        file = (STATIC / path.lstrip("/")).resolve()
        if path == "/":
            self._send(self._page().encode(), CONTENT_TYPES[".html"])
        elif file.is_relative_to(STATIC.resolve()) and file.is_file():
            content_type = CONTENT_TYPES.get(file.suffix, "application/octet-stream")
            self._send(file.read_bytes(), content_type)
        else:
            self._send_json({"code": "not_found"}, HTTPStatus.NOT_FOUND)

    def _page(self) -> str:
        """The page starts in the right language and colors, so nothing jumps while it loads."""
        chosen = self.server.tracker.preferences()
        direction = "rtl" if chosen["language"] == "he" else "ltr"
        page = (STATIC / "index.html").read_text(encoding="utf-8")
        return (
            page.replace("{language}", chosen["language"])
            .replace("{direction}", direction)
            .replace("{theme}", chosen["theme"])
        )

    def _send_problem(self, problem: InvalidInput, status: HTTPStatus) -> None:
        details = {"code": problem.code, "field": problem.field, "details": problem.details}
        self._send_json(details, status)

    def _send_json(self, value: Any, status: HTTPStatus = HTTPStatus.OK) -> None:
        text = json.dumps(value, ensure_ascii=False)
        self._send(text.encode(), CONTENT_TYPES[".json"], status)

    def _send(
        self,
        body: bytes,
        content_type: str,
        status: HTTPStatus = HTTPStatus.OK,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.send_response(status)
        everything = {
            "Content-Type": content_type,
            "Content-Length": str(len(body)),
            **SECURITY_HEADERS,
            **(headers or {}),
        }
        for name, value in everything.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: Any) -> None:
        """Stay quiet: the window only shows the address."""


def start_server(tracker: Tracker, port: int | None = None) -> Server:
    """Use the port that was asked for, or the first free one."""
    if port is not None:
        return Server(tracker, port)
    for candidate in range(FIRST_PORT, FIRST_PORT + PORTS_TO_TRY):
        try:
            return Server(tracker, candidate)
        except OSError:
            continue
    return Server(tracker, 0)


def serve(tracker: Tracker, port: int | None = None, open_browser: bool = True) -> None:
    server = start_server(tracker, port)
    print(f"Course Grades Tracker is running at {server.address}")
    print("Keep this window open while you use it. Press Ctrl+C to stop.", flush=True)
    if open_browser:
        webbrowser.open(server.address)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Stopped. Your grades are saved.")
    finally:
        server.server_close()
