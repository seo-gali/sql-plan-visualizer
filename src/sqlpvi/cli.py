"""Command line entry point; analysis lives in the core."""

import argparse
import io
import json
import sys
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from time import sleep

from sqlpvi.analyze import analyze
from sqlpvi.database import VENDOR_DIALECTS, DatabaseError, collect_database
from sqlpvi.parser import AnalysisError
from sqlpvi.recommend import recommend
from sqlpvi.render import read_notes, render_html
from sqlpvi.server import serve

MAX_SQL_BYTES = 1024 * 1024
# SQLGlot parses recursively; Python's default stops at about 45 nested parentheses.
RECURSION_LIMIT = 10_000


def _read_sql_bytes(path: Path) -> bytes:
    with path.open("rb") as stream:
        data = stream.read(MAX_SQL_BYTES + 1)
    if len(data) > MAX_SQL_BYTES:
        raise AnalysisError("SQL_INPUT_ERROR: SQL file exceeds the 1 MiB limit")
    return data


def main() -> int:
    sys.setrecursionlimit(max(sys.getrecursionlimit(), RECURSION_LIMIT))
    if isinstance(sys.stdout, io.TextIOWrapper):
        # A file name outside the console code page must not fail a finished report.
        sys.stdout.reconfigure(errors="backslashreplace")
    parser = argparse.ArgumentParser(prog="sqlpvi")
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("analyze", help="Analyze one SQL query")
    command.add_argument("file", type=Path)
    command.add_argument("--dialect")
    command.add_argument("--vendor", choices=tuple(VENDOR_DIALECTS), default="postgres")
    command.add_argument("--output", type=Path)
    command.add_argument("--format", choices=("html", "json"), default="html")
    command.add_argument(
        "--notes",
        type=Path,
        help="JSON file with an explanation to show in the HTML overview",
    )
    command.add_argument(
        "--watch",
        action="store_true",
        help="Rebuild static HTML when the SQL file changes",
    )
    command.add_argument(
        "--database",
        action="store_true",
        help="Collect a read-only estimated plan for the selected vendor",
    )
    command.add_argument(
        "--runtime",
        action="store_true",
        help="Execute the read-only query to measure its plan",
    )
    page = commands.add_parser("serve", help="Open a local page for pasting SQL")
    page.add_argument("--port", type=int, default=8765)
    page.add_argument("--no-open", action="store_true", help="Do not open the browser")
    args = parser.parse_args()
    if args.command == "serve":
        return serve(args.port, not args.no_open)
    if args.runtime and not args.database:
        parser.error("--runtime requires --database")
    if args.runtime and args.vendor != "postgres":
        parser.error("--runtime is supported only for PostgreSQL")
    if args.watch and (args.database or args.format != "html"):
        parser.error(
            "--watch supports static HTML only; omit --database and --format json"
        )
    if args.notes and (args.watch or args.format != "html"):
        parser.error("--notes supports HTML only; omit --watch and --format json")
    return _watch(args) if args.watch else _analyze_once(args)


def _watch(args: argparse.Namespace) -> int:
    previous = object()
    print(
        f"WATCH: {args.file}. Save SQL to rebuild; refresh HTML with F5. Ctrl+C to stop."
    )
    try:
        while True:
            try:
                current = sha256(_read_sql_bytes(args.file)).digest()
            except (OSError, AnalysisError):
                current = None
            if current != previous:
                previous = current
                if _analyze_once(args):
                    print(
                        "WATCH: analysis failed; report not updated. Fix the file and save again.",
                        file=sys.stderr,
                    )
            sleep(0.5)
    except KeyboardInterrupt:
        print("\nWATCH: stopped.")
        return 0


def _analyze_once(args: argparse.Namespace) -> int:
    try:
        output = args.output
        notes = (
            read_notes(_read_sql_bytes(args.notes).decode("utf-8-sig"))
            if args.notes
            else None
        )
        if args.format == "html" and output is None:
            output = args.file.with_suffix(".sqlpvi.html")
        if output and (
            output.resolve() == args.file.resolve()
            or (output.exists() and output.samefile(args.file))
        ):
            raise AnalysisError("OUTPUT_ERROR: output must not overwrite the SQL input")
        if output and args.notes and output.resolve() == args.notes.resolve():
            raise AnalysisError("OUTPUT_ERROR: output must not overwrite the notes")
        sql = (
            _read_sql_bytes(args.file)
            .decode("utf-8-sig")
            .replace("\r\n", "\n")
            .replace("\r", "\n")
        )
        dialect = args.dialect or VENDOR_DIALECTS[args.vendor]
        report = analyze(sql, str(args.file), dialect)
        if args.database:
            if args.runtime:
                print(
                    "RUNTIME: the read-only query will execute with timeouts.",
                    file=sys.stderr,
                )
                report.warnings.append(
                    "Runtime mode executed the read-only query; actual metrics are environment-dependent."
                )
            report.plan = collect_database(report, args.vendor, args.runtime)
        report.recommendations = recommend(report)
        result = (
            render_html(report, notes)
            if args.format == "html"
            else json.dumps(
                asdict(report),
                # A pipe uses the system code page; \u escapes survive any of them.
                ensure_ascii=output is None and not sys.stdout.isatty(),
                indent=2,
            )
        )
        if output:
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(result, encoding="utf-8")
            print(output)
        else:
            print(result)
        return 0
    except RecursionError:
        print("sqlpvi: SQL_UNSUPPORTED: SQL is nested too deeply", file=sys.stderr)
        return 1
    except (OSError, UnicodeError, AnalysisError, DatabaseError) as exc:
        print(f"sqlpvi: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
