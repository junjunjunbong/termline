"""Return a user-visible SessionStart message within the interactive startup budget."""
import json
import os
import signal
from contextlib import closing
from copy import copy
from pathlib import Path
from tempfile import TemporaryDirectory

import relate

from termline import batch
from termline.graph import writer
from termline.mcp_server import live_endpoint
from termline.project import Project, build_locked, plugin_project
from termline.review import QUEUED_PROPOSALS


def counts(project, db):
    queued = db.execute(QUEUED_PROPOSALS + "RETURN count(p) AS n").fetchone()["n"]
    groups = sum(r["status"] == "pending" for r in project.read("findings"))
    work = sum(r["action"] in ("rename", "review") for r in batch.plan(project, db)["mentions"])
    return queued + groups, work


def current_counts(project):
    if project.store.is_file():
        with closing(relate.connect(str(project.store), read_only=True)) as db:
            try:
                return counts(project, db)
            except batch.DocumentsChanged:
                pass
    # A fresh clone or an edit since the last scan still deserves a notice.
    # Build a disposable index without publishing anything to the team's folder.
    with TemporaryDirectory(dir=os.environ["CLAUDE_PLUGIN_DATA"]) as tmp:
        scratch = copy(project)
        scratch.store = Path(tmp) / "notice.rl"
        scratch.config = {**project.config, "corpus": [{**c, "rev": ""} for c in project.config.get("corpus", [])]}
        build_locked(scratch)
        with closing(relate.connect(str(scratch.store), read_only=True)) as db:
            return counts(scratch, db)


def notice(root):
    project = Project(plugin_project(root))
    try:
        with writer(project.store, timeout=0):
            proposals, work = current_counts(project)
    except (relate.OperationalError, ValueError):
        if live_endpoint(project.store):
            return "A shared termline server is running; ask it for the glossary"
        raise
    parts = []
    if proposals:
        parts.append(f"{proposals} glossary {'item waits' if proposals == 1 else 'items wait'} for /termline:review")
    if work:
        parts.append(f"{work} {'place needs' if work == 1 else 'places need'} /termline:apply")
    return " · ".join(parts)


if __name__ == "__main__":
    def expired(*_):
        raise TimeoutError()
    signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, 0.75)
    try:
        message = notice(os.environ["CLAUDE_PROJECT_DIR"])
        if message:
            print(json.dumps({"systemMessage": message}, ensure_ascii=False))
    except (OSError, ValueError, KeyError, relate.Error):
        pass
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
