"""Local page for pasting a query; static analysis only, never a database."""

import re
import sys
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

from sqlpvi.analyze import analyze
from sqlpvi.database import VENDOR_DIALECTS
from sqlpvi.parser import AnalysisError
from sqlpvi.render import Editor, render_page

HOST = "127.0.0.1"
MAX_SQL_BYTES = 1024 * 1024
# Percent encoding triples the size of non-ASCII text.
MAX_BODY_BYTES = 3 * MAX_SQL_BYTES + 1024
STACK_BYTES = 64 * 1024 * 1024


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    # On Windows this option would let a second server take the same port.
    allow_reuse_address = sys.platform != "win32"


class _Handler(BaseHTTPRequestHandler):
    timeout = 30

    def log_message(self, format: str, *args: object) -> None:
        """Queries and addresses stay out of the terminal."""

    def _trusted(self) -> bool:
        """Another site must not reach this page through the user's browser."""
        port = self.server.server_address[1]
        hosts = {f"{HOST}:{port}", f"localhost:{port}"}
        origin = self.headers.get("Origin")
        return self.headers.get("Host") in hosts and (
            origin is None or origin in {f"http://{host}" for host in hosts}
        )

    def _send(self, status: HTTPStatus, content: str) -> None:
        body = content.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if not self._trusted():
            self.send_error(HTTPStatus.FORBIDDEN)
        elif self.path != "/":
            self.send_error(HTTPStatus.NOT_FOUND)
        else:
            self._send(HTTPStatus.OK, render_page(None, Editor()))

    def do_POST(self) -> None:
        length = self.headers.get("Content-Length", "")
        if not self._trusted():
            self.send_error(HTTPStatus.FORBIDDEN)
        elif self.path != "/" or not length.isdecimal():
            self.send_error(HTTPStatus.BAD_REQUEST)
        elif int(length) > MAX_BODY_BYTES:
            self.close_connection = True
            self.send_error(HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
        else:
            form = parse_qs(
                self.rfile.read(int(length)).decode("utf-8", "replace"),
                keep_blank_values=True,
            )
            sql = form.get("sql", [""])[0].replace("\r\n", "\n").replace("\r", "\n")
            vendor = form.get("vendor", ["postgres"])[0]
            if vendor not in VENDOR_DIALECTS:
                vendor = "postgres"
            self._send(*_analyze(sql, vendor))


def _error_place(exc: AnalysisError) -> tuple[int, int, str] | None:
    found = getattr(exc.__cause__, "errors", None)
    if not found or not found[0].get("highlight"):
        return None
    first = found[0]
    # The parser reports the column where the token ends.
    column = max(1, first["col"] - len(first["highlight"]) + 1)
    return first["line"], column, first["highlight"]


def _analyze(sql: str, vendor: str) -> tuple[HTTPStatus, str]:
    editor = Editor(sql, vendor)
    try:
        if not sql.strip():
            raise AnalysisError("SQL_INPUT_ERROR: SQL is empty")
        if len(sql.encode("utf-8")) > MAX_SQL_BYTES:
            raise AnalysisError("SQL_INPUT_ERROR: SQL exceeds the 1 MiB limit")
        report = analyze(sql, "query.sql", VENDOR_DIALECTS[vendor])
        return HTTPStatus.OK, render_page(report, editor)
    except RecursionError:
        editor.error = "SQL_UNSUPPORTED: SQL is nested too deeply"
    except AnalysisError as exc:
        # SQLGlot underlines the failing token with terminal escape codes.
        editor.error = re.sub(r"\x1b\[[0-9;]*m", "", str(exc))
        editor.place = _error_place(exc)
    return HTTPStatus.BAD_REQUEST, render_page(None, editor)


def serve(port: int, open_browser: bool = True) -> int:
    threading.stack_size(STACK_BYTES)
    try:
        server = _Server((HOST, port), _Handler)
    except OSError as exc:
        print(f"sqlpvi: SERVER_ERROR: port {port}: {exc.strerror}", file=sys.stderr)
        return 1
    url = f"http://{HOST}:{server.server_address[1]}/"
    print(f"SERVE: {url} (this computer only). Ctrl+C to stop.", flush=True)
    if open_browser:
        webbrowser.open(url)
    with server:
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nSERVE: stopped.")
    return 0
