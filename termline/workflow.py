"""The steps behind the three commands people use: start, review and rename.

Claude Code's plugin, the project skills for Claude Code and Codex, and the CLI
all call these functions, so every client runs the same workflow.
"""

import os
from pathlib import Path

from . import api, batch, findings
from .graph import connect
from .project import PLUGIN_SELECTION, Project, build, init, local_review_dir


def ensure_line(path, line):
    if path.is_symlink():
        raise ValueError(f"Use a regular project file for {path.name}.")
    original = path.read_bytes() if path.exists() else b""
    if line.encode() not in original.splitlines():
        with path.open("ab") as stream:
            if original and not original.endswith(b"\n"):
                stream.write(b"\n")
            stream.write(line.encode() + b"\n")


def start(root, open_folder=None):
    """Initialize the project if needed, scan its Markdown and list it for the first review."""
    root = Path(root).resolve()
    open_folder = Path(open_folder).resolve() if open_folder else root
    if not root.is_relative_to(open_folder):
        raise ValueError("Choose a vocabulary folder inside the open project.")
    if not (root / "termline.toml").exists():
        root.mkdir(parents=True, exist_ok=True)
        ensure_line(root / ".gitattributes", "vocab/*.csv merge=union")
        ensure_line(root / ".gitignore", "*.termline-server.json")
    init(root, corpus_root=".", language="auto")
    project = Project(root)
    build(project, scan_corpus=True)
    with connect(project.store) as db:
        docs = findings.documents(project, db)
    relative = os.path.relpath(root, open_folder)
    marker = open_folder / PLUGIN_SELECTION
    if root == open_folder:
        marker.unlink(missing_ok=True)
    else:
        local_review_dir(open_folder)
        marker.write_text(relative, encoding="utf-8")
    return {"project": relative, "markdown": sorted(docs), "scope": findings.scope(project, docs)}


def plan_report(project, change):
    from .cli import add_plan_reasons
    corpora = project.config.get("corpus", [])
    root = project.root / corpora[0]["root"] if len(corpora) == 1 else project.root
    keeps, reviews = [], []
    with connect(project.store) as db:
        plan = api.plan(db, change)
        add_plan_reasons(db, plan["mentions"])
    for m in plan["mentions"]:
        site = {"file": os.path.relpath(root / m["path"], project.root), "line": m["line"], "text": m["surface"],
                "rule": m["rule"], "reason": m["reason"]}
        if m["action"] == "keep" and len(keeps) < 3:
            keeps.append(site)
        elif m["action"] == "review":
            reviews.append(site)
    return root, {"change": change, "counts": plan["counts"], "keep_examples": keeps, "review": reviews}


def rename(project, old, new, lang, decided_by, day=None):
    """Record the person's new standard name and report the passages it affects."""
    from .cli import record_rename
    decision = record_rename(project, old, new, lang, decided_by, day)
    build(project, scan_corpus=True)
    _, report = plan_report(project, decision["id"])
    return {"decision": decision, **report, "gaps": api.gaps(project.store, decision["id"], limit=50),
            "affected": {lang: c["rename"] + c["review"] for lang, c in report["counts"].items()},
            "next": "Review the affected passages, then confirm the document diff before it is applied."}


def scan(project, limit=50):
    """Rescan the documents and report what review should settle."""
    from .review import QUEUED_PROPOSALS
    build(project, scan_corpus=True)
    with connect(project.store) as db:
        docs = findings.documents(project, db)
        queued = db.execute(QUEUED_PROPOSALS + "RETURN count(p) AS n").fetchone()["n"]
        plan = batch.plan(project, db)
    places = {lang: {"rename": c["rename"], "review": c["review"]} for lang, c in plan["counts"].items()
              if c["rename"] or c["review"]}
    return {"markdown": sorted(docs), "scope": findings.scope(project, docs),
            "glossary_items": queued + len(findings.cards(project)), "document_places": places,
            "gaps": api.gaps(project.store, limit=limit)}
