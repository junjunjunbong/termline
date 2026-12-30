"""Serve a single local human review until Finish or thirty idle minutes."""

import argparse
import hmac
import json
import os
import secrets
import selectors
import sqlite3
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from functools import lru_cache
from importlib.resources import files
from pathlib import Path

from . import batch, findings
from .errors import plain_error
from .project import Project, build
from .review import Review, prepare

IDLE_SECONDS = 30 * 60


@lru_cache(maxsize=1)
def casefold_exceptions():
    # JavaScript has lowercase conversion, but no Unicode casefold operation.
    return {c: c.casefold() for c in map(chr, range(sys.maxunicode + 1)) if c.casefold() != c.lower()}


class ReviewPage:
    def __init__(self, review, address, token):
        self.review = review
        self.address = address
        self.origin = "http://" + address
        self.prefix = "/" + token + "/"
        self.finished = False
        self.active = time.monotonic()

    def dispatch(self, method, path, host, origin, body=None, site=None):
        parts = path.split("/", 2)
        if (host != self.address or len(parts) != 3 or not hmac.compare_digest(
                ("/" + parts[1] + "/").encode(), self.prefix.encode()) or site == "cross-site"
                or (origin is not None and origin != self.origin) or (method == "POST" and origin != self.origin)):
            return 403, {"error": "Review token or origin rejected."}
        endpoint = parts[2]
        try:
            if method == "GET" and endpoint == "":
                result = files("termline").joinpath("review.html").read_text(encoding="utf-8")
            elif method == "GET" and endpoint == "state":
                result = self.review.state()
                if not self.review.change:
                    result["casefold"] = casefold_exceptions()
            elif method == "POST" and endpoint == "evidence":
                result = {"text": self.review.evidence_text(body["id"])}
            elif method == "POST" and endpoint == "reviewer":
                self.review.set_reviewer(body["name"])
                result = {"reviewer": self.review.reviewer()}
            elif method == "POST" and endpoint == "decision":
                if not isinstance(body, dict) or set(body) - {"id", "choice", "text", "definition", "concept", "values"}:
                    raise ValueError("Invalid decision.")
                self.review.decide(body["id"], body["choice"], **{k: v for k,v in body.items() if k not in ("id","choice")})
                result = self.review.state()
            elif method == "POST" and endpoint == "undo":
                result = self.review.undo(body["id"])
            elif method == "POST" and endpoint == "accept-all":
                result = self.review.accept_all(body.get("later", ()))
            elif method == "POST" and endpoint == "approve-new":
                result = self.review.approve_new(body.get("later", ()))
            elif method == "POST" and endpoint == "finish":
                result = self.review.summary()
                self.finished = True
            else:
                return 404, {"error": "Unknown review action."}
            self.active = time.monotonic()
            return 200, result
        except (ValueError, TypeError, KeyError, OSError, sqlite3.Error) as exc:
            return 400, {"error": plain_error(exc)}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # The request path holds the review token.

    def setup(self):
        super().setup()
        self.connection.settimeout(4)

    def handle_request(self):
        body = None
        if self.command == "POST":
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 65536 or self.headers.get_content_type() != "application/json":
                    raise ValueError()
                body = json.loads(self.rfile.read(size))
            except (ValueError, OSError):
                self.send_error(400, "Expected a JSON request")
                return
        status, result = self.server.page.dispatch(self.command, self.path, self.headers.get("Host"),
                                                  self.headers.get("Origin"), body, self.headers.get("Sec-Fetch-Site"))
        html = isinstance(result, str)
        raw = (result if html else json.dumps(result, ensure_ascii=False)).encode()
        self.send_response(status)
        self.send_header("Content-Type", ("text/html" if html else "application/json") + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; "
                         "style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    do_GET = handle_request
    do_POST = handle_request


def serve(review, browser):
    review.state()
    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        page = ReviewPage(review, f"127.0.0.1:{server.server_port}", secrets.token_urlsafe(32))
        server.page = page
        server.timeout = 1
        url = page.origin + page.prefix
        print(json.dumps({"url": url}), flush=True)
        if browser:
            threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()
        while not page.finished and time.monotonic() - page.active < IDLE_SECONDS:
            server.handle_request()


def launch(project, session, browser):
    # The plugin keeps bytecode outside its own folder. Pass that on, or write none.
    bytecode = ["-X", f"pycache_prefix={sys.pycache_prefix}"] if sys.pycache_prefix else ["-B"]
    args = [sys.executable, "-Es", *bytecode, "-m", "termline.review_server", "--project", str(project.root.resolve()),
            "serve", session]
    if not browser:
        args.append("--no-browser")
    with (project.root / session / "server.log").open("w+b") as log:
        proc = subprocess.Popen(args, cwd=Path(__file__).resolve().parent.parent, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=log, start_new_session=True)
        with proc.stdout, selectors.DefaultSelector() as selector:
            selector.register(proc.stdout, selectors.EVENT_READ)
            if selector.select(timeout=10):
                ready = proc.stdout.readline()
                if ready:
                    return json.loads(ready)
            proc.terminate()
            proc.wait(timeout=5)
            log.seek(0)
            raise ValueError(log.read().decode().strip() or "The local review server could not start.")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="termline review")
    parser.add_argument("--project", type=Path, default=Path(os.environ.get("CLAUDE_PROJECT_DIR", ".")))
    sub = parser.add_subparsers(dest="command", required=True)
    scan = sub.add_parser("scan", help="rescan the documents and report what review should settle")
    scan.add_argument("--path", help="limit document discovery and gaps to this project path")
    prep = sub.add_parser("prepare")
    mode = prep.add_mutually_exclusive_group()
    mode.add_argument("--change", help="the passages of one recorded rename")
    mode.add_argument("--documents", "--all", dest="all", action="store_true",
                      help="every document place that does not follow the glossary")
    mode.add_argument("--findings", metavar="FILE", help="start: file JSON findings (- for stdin) and review only them")
    mode.add_argument("--add-findings", metavar="FILE",
                      help="review: file JSON findings (- for stdin), then review every open glossary item")
    prep.add_argument("--path", help="limit this review's document stage to this project path")
    for name in ("continue", "suggest", "open", "serve", "status", "decide", "apply"):
        cmd = sub.add_parser(name)
        cmd.add_argument("session")
        if name == "suggest":
            cmd.add_argument("--file", type=Path)
        if name in ("open", "serve"):
            cmd.add_argument("--no-browser", action="store_true")
        if name == "decide":
            cmd.add_argument("--line", required=True)
            cmd.add_argument("--decided-by", help="reviewer name when Git has none")
        if name == "apply":
            cmd.add_argument("--token", required=True)
    args = parser.parse_args(argv)
    try:
        project = Project(args.project.resolve())
        if args.command == "scan":
            from .workflow import scan
            result = scan(project, path=args.path)
        elif args.command == "prepare":
            if args.path and args.change:
                raise ValueError("--path is unavailable with --change; a rename reviews all of its affected passages.")
            limit = batch.limit_path(project, args.path)
            supplied = args.findings if args.findings is not None else args.add_findings
            if args.all or supplied is not None or not project.store.is_file():
                build(project, scan_corpus=True)
            submitted = None
            if supplied is not None:
                data = sys.stdin.read() if supplied == "-" else Path(supplied).read_text()
                submitted = findings.submit(project, json.loads(data))
            result = prepare(project, batch.ALL if args.all else args.change,
                             limit=limit,
                             submitted=submitted if args.findings is not None else None)
            if args.all and not result["items"] and not result["automatic"]["rename"]:
                review = Review(project, result["session"])
                summary = review.summary()
                if not summary["changes"]:
                    print("Nothing to apply.")
                    if summary.get("gap_notice"):
                        print(summary["gap_notice"])
                    return 0
        elif args.command == "continue":
            from .workflow import continue_review
            result = continue_review(project, args.session)
        else:
            review = Review(project, args.session)
            session = review.snapshot["session"]
            if args.command == "suggest":
                entries = json.loads(args.file.read_text() if args.file else sys.stdin.read())
                review.suggestions(entries)
                result = {"file": session + "/suggestions.json", "suggestions": len(entries)}
            elif args.command == "open":
                review.state()
                result = launch(project, session, not args.no_browser)
            elif args.command == "serve":
                serve(review, not args.no_browser)
                return 0
            elif args.command == "decide":
                if args.decided_by:
                    review.set_reviewer(args.decided_by)
                review.chat(args.line)
                result = review.summary()
            else:
                result = review.summary(getattr(args, "token", None))
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ValueError, sqlite3.Error, KeyError, TypeError) as exc:
        parser.exit(1, f"termline: {plain_error(exc)}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
