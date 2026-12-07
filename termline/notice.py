"""Tell the person at session start which document places wait for review, within the startup budget.

Claude Code's plugin and the project hooks for Claude Code and Codex print the same line.
Pending proposals and findings are not announced; the person sees them when running review.
"""
import argparse
import json
import signal
import tempfile
from contextlib import closing
from copy import copy
from pathlib import Path

import relate

from . import batch
from .graph import writer
from .project import Project, build_locked

BUDGET_SECONDS = 0.75


def counts(project, db):
    """Document places that do not follow a recorded decision yet."""
    return sum(r["action"] in ("rename", "review") for r in batch.plan(project, db)["mentions"])


def current_counts(project, scratch_dir=None):
    if project.store.is_file():
        with closing(relate.connect(str(project.store), read_only=True)) as db:
            try:
                return counts(project, db)
            except batch.DocumentsChanged:
                pass
    # A fresh clone or an edit since the last scan still deserves a notice.
    # Build a disposable index without publishing anything to the team's folder.
    with tempfile.TemporaryDirectory(dir=scratch_dir) as tmp:
        scratch = copy(project)
        scratch.store = Path(tmp) / "notice.rl"
        scratch.config = {**project.config, "corpus": [{**c, "rev": ""} for c in project.config.get("corpus", [])]}
        build_locked(scratch)
        with closing(relate.connect(str(scratch.store), read_only=True)) as db:
            return counts(scratch, db)


def notice(root, review="review", scratch_dir=None):
    from .mcp_server import live_endpoint
    project = Project(root)
    try:
        with writer(project.store, timeout=0):
            work = current_counts(project, scratch_dir)
    except (relate.OperationalError, ValueError):
        if live_endpoint(project.store):
            return "A shared termline server is running; ask it for the glossary"
        raise
    if not work:
        return ""
    return f"{work} document {'place waits' if work == 1 else 'places wait'} for {review}"


def emit(root, review="review", scratch_dir=None):
    """Print the SessionStart systemMessage, or nothing when idle, busy or out of time."""
    def expired(*_):
        raise TimeoutError()
    signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, BUDGET_SECONDS)
    try:
        message = notice(root, review, scratch_dir)
        if message:
            print(json.dumps({"systemMessage": message}, ensure_ascii=False))
    except (OSError, ValueError, KeyError, relate.Error):
        pass
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--review", default="review", help="how the person runs review in this client")
    args = parser.parse_args(argv)
    if (args.project / "termline.toml").is_file():
        emit(args.project, args.review)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
