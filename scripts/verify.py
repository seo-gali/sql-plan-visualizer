"""Run the repository's repeatable verification steps without provisioning or publishing."""

import argparse
import hashlib
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://seo-gali.github.io/sql-plan-visualizer/"
PUBLISHED_PAGES = ["index.html", "usage.html", "security.html"]
RECEIPT = "docs/resource-integrity-2026-11-21.json"
JOIN = ROOT / "fixtures/sql/join.sql"
TEST_PORTS = {"postgres": 55432, "mariadb": 53306, "sqlserver": 14330}


class CheckFailed(Exception):
    pass


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def relative_file(root, name):
    path = (root / name).resolve()
    if Path(name).is_absolute() or not path.is_relative_to(root):
        raise CheckFailed(f"Path must be relative to {root}: {name}")
    return path


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def match_file(path, expected):
    if not re.fullmatch(r"[0-9a-fA-F]{64}", expected):
        raise CheckFailed(f"Missing or invalid SHA-256 for {path}")
    if sha256(path) != expected.lower():
        raise CheckFailed(f"SHA-256 mismatch: {path}")


def run_command(command, log, *, env=None, private=False):
    try:
        result = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, timeout=90, check=False)
    except subprocess.TimeoutExpired:
        raise CheckFailed(f"{log.stem}: timed out") from None
    if private:
        # Some DB driver errors include connection details.
        log.write_text(f"Exit code: {result.returncode}\n", encoding="utf-8")
    else:
        log.write_bytes(result.stdout + result.stderr)
    if result.returncode:
        raise CheckFailed(f"{log.stem}: exit {result.returncode}; see {log.name}")


def verify_resources(manifest):
    entries = json.loads(manifest.read_text(encoding="utf-8-sig"))
    if not isinstance(entries, list) or not entries:
        raise CheckFailed("Resource manifest requires a non-empty list")
    for entry in entries:
        if not isinstance(entry, dict) or not all(
            isinstance(entry.get(key), str) and entry[key].strip()
            for key in ("source", "version")
        ):
            raise CheckFailed("Resource manifest requires source and version for each file")
        match_file(relative_file(ROOT, entry["path"]), entry["sha256"])
    return [{key: entry[key] for key in ("path", "source", "version", "sha256")} for entry in entries]


def verify_environment(out, scratch):
    run_command(
        ["uv", "--cache-dir", str(scratch / "uv"), "--offline", "lock", "--check"],
        out / "lock.log",
    )
    receipt = json.loads((ROOT / RECEIPT).read_text(encoding="utf-8"))
    for entry in receipt["Inputs"]:
        if entry["Path"] in {"uv.lock", "pyproject.toml"}:
            match_file(relative_file(ROOT, entry["Path"]), entry["Sha256"])
    payload = next(
        entry for entry in receipt["LocalEvidence"]
        if entry["Path"].endswith("/wheel-payloads.json")
    )
    path = relative_file(ROOT, payload["Path"])
    match_file(path, payload["Sha256"])
    packages = json.loads(path.read_text(encoding="utf-8"))["Packages"]
    venv = (ROOT / ".venv").resolve()
    count = 0
    for package in packages:
        for entry in package["Files"]:
            match_file(relative_file(venv, entry["InstalledPath"]), entry["ExpectedSha256"])
            count += 1
    if not count:
        raise CheckFailed("No installed files in the wheel receipt")
    return {"lock": "pass", "installed_files": count, "receipt": RECEIPT}


def fixture_environment(dbms):
    env = os.environ.copy()
    vendor = dbms.upper()
    test_key = f"SQLPVI_TEST_{vendor}_URL"
    test_url = env.get(test_key)
    port = TEST_PORTS[dbms]
    try:
        url = urlsplit(test_url or "")
        valid = (
            url.scheme == {"postgres": "postgresql"}.get(dbms, dbms)
            and url.hostname == "127.0.0.1"
            and url.port == port
            and url.path == "/sqlpvi"
            and url.username == "sqlpvi_reader"
            and not url.query
            and not url.fragment
        )
    except ValueError:
        valid = False
    if not valid:
        raise CheckFailed(f"Set {test_key} for the loopback Compose fixture on port {port}")
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=2):
            pass
    except OSError:
        raise CheckFailed(f"{dbms} fixture port {port} is unavailable") from None
    env[f"SQLPVI_{vendor}_URL"] = test_url
    return env


def generate_report(out, scratch, dbms, env):
    report = out / "report.html"
    venv = ROOT / ".venv"
    # Load only the project source and the verified wheel installation.
    launch = (
        "import runpy, sys; src, site = sys.argv[1:3]; "
        "sys.path[:0] = [src, site]; sys.argv = ['sqlpvi', *sys.argv[3:]]; "
        "runpy.run_module('sqlpvi', run_name='__main__')"
    )
    args = [
        str(venv / "Scripts/python.exe"), "-I", "-S", "-B",
        "-X", f"pycache_prefix={scratch / 'bytecode'}", "-c", launch,
        str(ROOT / "src"), str(venv / "Lib/site-packages"),
        "analyze", str(JOIN), "--output", str(report),
    ]
    if dbms:
        args.extend(["--database", "--vendor", dbms])
    run_command(args, out / "sqlpvi.log", env=env, private=bool(dbms))
    return report


def check_published(out, names):
    revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, timeout=10, stderr=subprocess.DEVNULL,
    ).decode("ascii").strip()
    opener = build_opener(NoRedirects())
    results = []
    for name in names:
        if not re.fullmatch(r"(?:[a-zA-Z0-9_-]+/)*[a-zA-Z0-9_-]+\.html", name):
            raise CheckFailed(f"Use an HTML path relative to docs/: {name}")
        blob = subprocess.run(
            ["git", "cat-file", "blob", f"{revision}:docs/{name}"],
            cwd=ROOT, capture_output=True, timeout=10, check=False,
        )
        if blob.returncode:
            raise CheckFailed(f"File absent in the current commit: docs/{name}")
        url = SITE + quote(name)
        expected = hashlib.sha256(blob.stdout).hexdigest()
        record = {"url": url, "revision": revision, "sha256": expected}
        results.append(record)
        try:
            request = Request(url, headers={"Cache-Control": "no-cache"})
            with opener.open(request, timeout=10) as response:
                remote = response.read(len(blob.stdout) + 1)
            if len(remote) > len(blob.stdout):
                record["status"] = "size_mismatch"
            else:
                record["received_sha256"] = hashlib.sha256(remote).hexdigest()
                record["status"] = "pass" if record["received_sha256"] == expected else "mismatch"
        except HTTPError as error:
            record["status"] = f"http_{error.code}"
        except (URLError, OSError):
            record["status"] = "unreachable"
        (out / "published.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    failed = [item["url"] for item in results if item["status"] != "pass"]
    if failed:
        raise CheckFailed("Published files did not match; see published.json")
    return results


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("scope", choices=["Docs", "Report", "Integrity", "Database", "Published"])
    parser.add_argument("--dbms", choices=TEST_PORTS, default="postgres")
    parser.add_argument("--output-root", type=Path, default=ROOT / "artifacts/verification")
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--published-file", action="append", default=[])
    args = parser.parse_args()
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    try:
        args.output_root.mkdir(exist_ok=True, parents=True)
        out = Path(tempfile.mkdtemp(prefix=f"{stamp}-{args.scope.lower()}-", dir=args.output_root)).resolve()
    except OSError as error:
        print(f"FAIL: Cannot write evidence. Set --output-root to a writable folder. {error}", file=sys.stderr)
        return 1
    result = {"scope": args.scope, "started_utc": stamp, "status": "failed"}
    print(f"Evidence: {out}", flush=True)
    try:
        dbms = args.dbms if args.scope == "Database" else None
        env = fixture_environment(dbms) if dbms else None
        if args.manifest:
            result["external_files"] = verify_resources(args.manifest)
        if args.scope == "Published":
            result["published"] = check_published(out, args.published_file or PUBLISHED_PAGES)
        else:
            with tempfile.TemporaryDirectory(prefix=".scratch-", dir=out, ignore_cleanup_errors=True) as temp:
                scratch = Path(temp)
                if args.scope != "Docs":
                    result["integrity"] = verify_environment(out, scratch)
                if args.scope != "Integrity":
                    if args.scope == "Docs":
                        browser_args = [str(ROOT / "docs")]
                    else:
                        report = generate_report(out, scratch, dbms, env)
                        result["report"] = report.name
                        browser_args = [str(report), str(JOIN), dbms or ""]
                    run_command(
                        ["node", str(ROOT / "scripts/verify-browser.mjs"), str(out), str(scratch), *browser_args],
                        out / "browser.log",
                    )
                    result["browser"] = json.loads((out / "browser.log").read_text(encoding="utf-8"))
        result["status"] = "passed"
    except (CheckFailed, OSError, ValueError, KeyError, TypeError, StopIteration, subprocess.SubprocessError) as error:
        result["error"] = str(error)
        print(f"FAIL: {error}", file=sys.stderr)
    finally:
        if result["status"] == "failed" and (out / "published.json").is_file():
            result["published"] = json.loads((out / "published.json").read_text(encoding="utf-8"))
        (out / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    if result["status"] == "passed":
        print(f"PASS: {args.scope}")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
