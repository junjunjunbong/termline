"""The steps behind the three commands people use: start, review and rename.

Claude Code's plugin, the project skills for Claude Code and Codex, and the CLI
all call these functions, so every client runs the same workflow.
"""

import os
from collections import Counter
from pathlib import Path

from . import api, batch, findings
from .graph import connect, writer
from .project import PLUGIN_SELECTION, Project, apply_generation, build, init, local_review_dir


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


def scan(project, limit=50, *, path=None):
    """Rescan the documents and report what review should settle."""
    from .gaps import find
    from .review import QUEUED_PROPOSALS
    selected = batch.limit_path(project, path)
    build(project, scan_corpus=True)
    with connect(project.store) as db:
        docs = findings.documents(project, db)
        scope = findings.scope(project, docs)
        if selected:
            docs = {name: value for name, value in docs.items() if Path(name).is_relative_to(selected)}
            scope.update(documents=len(docs), languages=dict(sorted(Counter(lang for lang, _ in docs.values()).items())),
                         path=selected)
        queued = db.execute(f"SELECT count(*) FROM proposals WHERE {QUEUED_PROPOSALS}").fetchone()[0]
        plan = batch.plan(project, db, selected)
        ids = None
        if selected:
            ids = [r["id"] for r in db.execute(
                "SELECT p.id, d.project_path FROM passages p JOIN documents d ON d.id = p.document_id")
                if r["project_path"] in docs]
        gaps = find(db, ids=ids, limit=limit)
    places = {lang: {"rename": c["rename"], "review": c["review"]} for lang, c in plan["counts"].items()
              if c["rename"] or c["review"]}
    return {"markdown": sorted(docs), "scope": scope,
            "glossary_items": queued + len(findings.cards(project)), "document_places": places,
            "gaps": gaps}


def continue_review(project, session):
    """Continue the same workflow from glossary decisions to a scoped document review.

    Preparing or continuing a review never changes documents. A person still
    reviews the passages and confirms the exact diff before the existing apply.
    """
    from .review import Review, prepare
    from .review_undo import dump, read

    source = Review(project, session)
    if source.change:
        review = source
    else:
        link = source.directory / "continuation.json"
        # Use the source card lock so continuing cannot race with a decision on
        # that page. Do not call source.summary() while holding this lock.
        with writer(source.directory / "items.json", timeout=1):
            if link.exists():
                saved = read(link)
                review = Review(project, saved["session"])
                review.validate_continuation(source)
            else:
                if source.snapshot.get("generation") != apply_generation(project.root, source.change):
                    raise ValueError("This review has already been applied. Prepare a new review.")
                build(project, scan_corpus=True)
                source_fingerprint = source.continuation_fingerprint()
                snapshot = prepare(project, batch.ALL, limit=source.snapshot.get("limit"))
                snapshot.update(workflow=source.snapshot.get("workflow", source.snapshot["session"]),
                                previous=source.snapshot["session"], source_fingerprint=source_fingerprint,
                                reviewer=source.reviewer())
                review = Review(project, snapshot["session"])
                dump(review.directory / "items.json", snapshot)
                review = Review(project, snapshot["session"])
                review.validate_continuation(source)
                dump(link, {"session": snapshot["session"]})
    # summary() has its own card/source locks and checks stale documents. Call it
    # after releasing the source lock, including when the child already exists.
    summary = review.summary()
    applied = bool(summary.get("applied"))
    ready = not applied and bool(summary["remaining"] or summary.get("changes"))
    return {**review.snapshot, "ready": ready, "applied": applied,
            "next_step": {"command": "review open", "session": review.snapshot["session"]} if ready else None,
            "message": ("This review has already been applied." if applied else
                        summary["message"] if ready else "Nothing to apply."),
            "left_for_later": summary["left_for_later"],
            **({"diff_summary": summary["diff_summary"]} if applied else {}),
            **({"gap_notice": summary["gap_notice"]} if summary.get("gap_notice") else {})}
